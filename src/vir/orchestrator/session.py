"""Session orchestration for one case (capture + input + trace + evaluation)."""

from __future__ import annotations

import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from vir.assertions.engine import evaluate_trace
from vir.contracts.calibration import CalibrationBundle
from vir.contracts.intent import PhaseWindows
from vir.contracts.observation import Observation
from vir.contracts.project import HandleSpec
from vir.contracts.results import CaseResult, Status
from vir.contracts.trace import FrameObservations, FrameRef, Trace, TraceMeta
from vir.project.loader import CaseSpec
from vir.report.artifacts import dump_failure_artifacts
from vir.report.render import render_report
from vir.tolerance.sigma import SigmaInputs
from vir.trace.store import save_trace

HOVER_S = 0.4
SETTLE_S = 0.8
FRAME_FPS = 60.0
INTENT_RATE = 120.0


class _Recorder:
    def __init__(self, out_root: Path, viewport: tuple[int, int]) -> None:
        self.out_root = out_root
        self.viewport = viewport
        self.frames: list[FrameRef] = []
        self.observations: list[FrameObservations] = []
        self.pixels: dict[int, np.ndarray] = {}

    def add(self, t: float, image: np.ndarray, observations: list[Observation]) -> None:
        index = len(self.frames)
        path = f"frames/{index:06d}.png"
        self.frames.append(FrameRef(t=float(t), index=index, full_path=path))
        self.observations.append(
            FrameObservations(t=float(t), frame_index=index, observations=observations)
        )
        self.pixels[index] = np.asarray(image, dtype=np.uint8)


def _frame_event(event: Any, x: float, y: float):
    event.x = float(x)
    event.y = float(y)
    return event


def run_case(
    source: Any,
    driver: Any,
    perception: Any,
    spec: HandleSpec,
    case: CaseSpec,
    out_root: Path,
    calib: CalibrationBundle | None = None,
    still_ref: np.ndarray | None = None,
    sigma: SigmaInputs | None = None,
    realtime: bool = True,
) -> CaseResult:
    """Execute one hover/drag/settle case and evaluate the stored trace."""
    del still_ref
    sigma = sigma or SigmaInputs()
    viewport = tuple(getattr(perception, "viewport_size", (1280, 720)))
    width, height = viewport
    recorder = _Recorder(Path(out_root), viewport)
    start_uv = case.start_hint_uv
    travel = float(case.travel_px)
    duration = travel / max(case.speed_px_s, 1e-9)
    intent: list[Any] = []

    def pace(target: float) -> None:
        if not realtime:
            return
        while time.perf_counter() < target:
            time.sleep(0.0005)

    source.start()
    try:
        driver.move(float(start_uv[0]), float(start_uv[1]))
        start_time = time.perf_counter()
        next_frame = start_time
        if realtime:
            while time.perf_counter() - start_time < HOVER_S:
                pace(next_frame)
                t, image = source.grab()
                frame_obs = perception.process_frame(t, len(recorder.frames), image)
                recorder.add(t, image, frame_obs.observations)
                next_frame += 1.0 / FRAME_FPS
        else:
            for _ in range(12):
                t, image = source.grab()
                frame_obs = perception.process_frame(t, len(recorder.frames), image)
                recorder.add(t, image, frame_obs.observations)

        press_event = driver.press("left")
        press_t = float(press_event.t)
        intent.append(_frame_event(press_event, float(start_uv[0]), float(start_uv[1])))
        drag_start = press_t
        drag_steps = max(1, int(round(duration * INTENT_RATE)))
        next_frame = time.perf_counter()
        for step in range(1, drag_steps + 1):
            progress = step / drag_steps
            x_uv = start_uv[0] + (travel * progress) / width
            y_uv = start_uv[1]
            target_time = drag_start + step / INTENT_RATE
            pace(target_time)
            event = _frame_event(driver.move(x_uv, y_uv), x_uv, y_uv)
            intent.append(event)
            if not realtime or time.perf_counter() >= next_frame:
                t, image = source.grab()
                frame_obs = perception.process_frame(t, len(recorder.frames), image)
                recorder.add(t, image, frame_obs.observations)
                next_frame += 1.0 / FRAME_FPS

        release_event = driver.release("left")
        release_t = float(release_event.t)
        x_end = start_uv[0] + travel / width
        intent.append(_frame_event(release_event, x_end, start_uv[1]))
        settle_start = time.perf_counter()
        next_frame = settle_start
        if realtime:
            while time.perf_counter() - settle_start < SETTLE_S:
                pace(next_frame)
                t, image = source.grab()
                frame_obs = perception.process_frame(t, len(recorder.frames), image)
                recorder.add(t, image, frame_obs.observations)
                next_frame += 1.0 / FRAME_FPS
        else:
            for _ in range(12):
                t, image = source.grab()
                frame_obs = perception.process_frame(t, len(recorder.frames), image)
                recorder.add(t, image, frame_obs.observations)
    finally:
        source.stop()

    end_t = recorder.frames[-1].t if recorder.frames else release_t + SETTLE_S
    phases = PhaseWindows(
        hover=(start_time, press_t),
        drag=(drag_start, release_t),
        settle=(release_t, end_t),
        press_t=press_t,
        release_t=release_t,
    )
    run_id = uuid.uuid4().hex
    meta = TraceMeta(
        schema_version="1.0",
        run_id=run_id,
        case_id=case.case_id,
        created_at=datetime.now().isoformat(timespec="seconds"),
        viewport_rect=(0, 0, width, height),
        dpi_scale=1.0,
        monitor_origin=(0, 0),
        color_space="srgb",
        render_profile_id="synthetic-default",
        intent_clock_domain=getattr(driver, "clock_domain", "os_monotonic"),
        camera_fingerprint="syntheticcamera0",
        platform="synthetic",
        sigma_inputs=sigma.to_dict(),
    )
    trace = Trace(
        meta=meta,
        frames=recorder.frames,
        intent=intent,
        observations=recorder.observations,
        phases=phases,
        calibration_id="calibration" if calib is not None else None,
    )
    trace_dir = save_trace(trace, recorder.pixels, Path(out_root))
    result = evaluate_trace(trace, spec, calib, sigma, case.predicates)
    render_report([result], trace_dir / "artifacts", sigma_inputs=sigma.to_dict())
    if any(predicate.status is Status.FAIL for predicate in result.predicates):
        dump_failure_artifacts(trace, result, trace_dir / "artifacts", frames=recorder.pixels)
    return result
