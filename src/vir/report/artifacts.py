"""Failure diagnostics: curves, annotated frames, lag fit and world residuals."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from vir.assertions import observation_px
from vir.contracts.calibration import FaceCalibrationData
from vir.contracts.results import CaseResult, PredicateResult, Status
from vir.contracts.trace import Trace
from vir.geometry.face import FaceCalibration
from vir.stats.lag import estimate_lag
from vir.stats.resample import resample_intent
from vir.stats.robust import max_abs, p50, p95
from vir.trace.store import load_frame

CURVE_COLUMNS = [
    "t",
    "intent_x_px",
    "intent_y_px",
    "obs_x_px",
    "obs_y_px",
    "residual_px",
]
WORLD_COLUMNS = ["t", "world_u", "world_v", "delta_u", "delta_v"]
WORLD_PREDICATES = {"A8", "A9", "A10"}


def _as_case(result: CaseResult | PredicateResult, trace: Trace) -> CaseResult:
    if isinstance(result, CaseResult):
        return result
    return CaseResult(
        case_id=trace.meta.case_id,
        verdict="fail",
        predicates=[result],
        degradations=[],
        delta_ms=None,
        artifacts_dir=None,
    )


def _target_id(trace: Trace) -> str:
    for frame in trace.observations:
        if frame.observations:
            return frame.observations[0].id
    return "target"


def _series(trace: Trace) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    handle_id = _target_id(trace)
    width, height = trace.meta.viewport_rect[2:]
    times: list[float] = []
    h_px: list[np.ndarray] = []
    for frame in trace.observations:
        match = next(
            (observation for observation in frame.observations if observation.id == handle_id),
            None,
        )
        point = observation_px(match, (width, height)) if match is not None else None
        if point is None:
            continue
        times.append(frame.t)
        h_px.append(point)
    t = np.asarray(times, dtype=np.float64)
    h = np.asarray(h_px, dtype=np.float64)
    c = resample_intent(trace.intent, t) * np.array([width, height], dtype=np.float64)
    residuals = np.linalg.norm(h - c, axis=1)
    return t, c, h, residuals


def _tau_scalar(value: Any) -> float:
    if isinstance(value, dict):
        return float(max(value.values())) if value else 0.0
    return float(value)


def _write_curves(
    t: np.ndarray,
    c: np.ndarray,
    h: np.ndarray,
    residual: np.ndarray,
    path: Path,
) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(CURVE_COLUMNS)
        for i in range(len(t)):
            writer.writerow(
                [
                    f"{t[i]:.6f}",
                    f"{c[i, 0]:.6f}",
                    f"{c[i, 1]:.6f}",
                    f"{h[i, 0]:.6f}",
                    f"{h[i, 1]:.6f}",
                    f"{residual[i]:.6f}",
                ]
            )


def _write_world(
    trace: Trace,
    calib: FaceCalibrationData | None,
    path: Path,
) -> None:
    if calib is None:
        return
    face = FaceCalibration.from_data(calib)
    handle_id = _target_id(trace)
    width, height = trace.meta.viewport_rect[2:]
    rows: list[list[float]] = []
    start: np.ndarray | None = None
    for frame in trace.observations:
        match = next(
            (observation for observation in frame.observations if observation.id == handle_id),
            None,
        )
        point = observation_px(match, (width, height)) if match is not None else None
        if point is None:
            continue
        world = face.px_to_world(point)
        if start is None:
            start = world
        rows.append(
            [
                frame.t,
                float(world[0]),
                float(world[1]),
                float(world[0] - start[0]),
                float(world[1] - start[1]),
            ]
        )
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(WORLD_COLUMNS)
        for row in rows:
            writer.writerow([f"{row[0]:.6f}", *[f"{value:.6f}" for value in row[1:]]])


def _annotate(
    frame: np.ndarray,
    point: tuple[float, float],
    failed: bool,
) -> np.ndarray:
    output = frame.copy()
    x, y = int(round(point[0])), int(round(point[1]))
    cv2.drawMarker(
        output,
        (x, y),
        (0, 255, 0),
        markerType=cv2.MARKER_CROSS,
        markerSize=16,
        thickness=2,
    )
    if failed:
        cv2.rectangle(output, (x - 14, y - 14), (x + 14, y + 14), (255, 0, 0), 2)
    return output


def dump_failure_artifacts(
    trace: Trace,
    result: CaseResult | PredicateResult,
    out_dir: Path,
    frames: dict[int, np.ndarray] | None = None,
    trace_dir: Path | None = None,
    calib: FaceCalibrationData | None = None,
) -> None:
    """Write curves.csv, annotated failure frames, lag.json and optional world.csv."""
    case = _as_case(result, trace)
    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    t, c, h, residual = _series(trace)
    if len(t) == 0:
        raise ValueError("trace has no observations for artifacts")
    _write_curves(t, c, h, residual, output / "curves.csv")

    primary_predicate = next(
        (item for item in case.predicates if item.status is Status.FAIL),
        case.predicates[0] if case.predicates else None,
    )
    tau = _tau_scalar(primary_predicate.tau) if primary_predicate is not None else 0.0
    failing = np.nonzero(residual >= max(tau, float(np.max(residual))))[0]
    center_index = int(failing[0]) if len(failing) else int(np.argmax(residual))
    start = max(0, center_index - 5)
    end = min(len(trace.frames) - 1, center_index + 5)

    directory = trace_dir if trace_dir is not None else output.parent
    for index in range(start, end + 1):
        if index >= len(trace.frames):
            break
        ref = trace.frames[index]
        if frames is not None and ref.index in frames:
            image = frames[ref.index]
        else:
            try:
                image = load_frame(directory, ref)
            except Exception:
                continue
        point = (float(h[index, 0]), float(h[index, 1])) if index < len(h) else (0.0, 0.0)
        annotated = _annotate(image, point, index == center_index)
        cv2.imwrite(
            str(output / f"frame_{ref.index:06d}.png"),
            cv2.cvtColor(annotated, cv2.COLOR_RGB2BGR),
        )

    axis = c[-1] - c[0]
    if np.linalg.norm(axis) <= 1e-12:
        axis = np.array([1.0, 0.0])
    lag = estimate_lag(h, c, t, drag_axis=axis)
    lag_payload = {
        "delta_s": lag.delta_s,
        "delta_ms": lag.delta_s * 1000.0,
        "corr": lag.corr,
        "uniform_segment": lag.uniform_segment,
        "residual_p50": p50(residual),
        "residual_p95": p95(residual),
        "residual_max": max_abs(residual),
    }
    (output / "lag.json").write_text(json.dumps(lag_payload, indent=2), encoding="utf-8")

    if primary_predicate is not None and primary_predicate.predicate in WORLD_PREDICATES:
        _write_world(trace, calib, output / "world.csv")
