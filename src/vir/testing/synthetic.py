"""Synthetic drag-trace factory used by every predicate test (SPEC §5.9.1)."""

from __future__ import annotations

import hashlib
import math

import numpy as np
from numpy.typing import NDArray

from vir.contracts.calibration import (
    CalibrationBundle,
    Edge1DData,
    FaceCalibrationData,
    ReferencePoint,
)
from vir.contracts.intent import Button, IntentEvent, IntentKind, Phase, PhaseWindows
from vir.contracts.observation import HandleClass, HandleState, Observation
from vir.contracts.trace import FrameObservations, FrameRef, Trace, TraceMeta
from vir.geometry.errormap import build_sigma_map, convex_hull
from vir.geometry.homography import apply_h, solve_homography
from vir.geometry.projective1d import solve_projective_1d
from vir.tolerance.sigma import SigmaInputs

FloatArray = NDArray[np.float64]

TARGET_HANDLE_ID = "target"
INTENT_RATE_HZ = 120.0
OTHER_SIZE_PX = 16.0


def _run_id(seed: int, travel_px: float, fps: float) -> str:
    payload = f"synthetic:{seed}:{travel_px}:{fps}".encode()
    return hashlib.sha256(payload).hexdigest()[:32]


def _appearance(handle_id: str, state: HandleState) -> str:
    return hashlib.sha256(f"{handle_id}:{state.value}".encode()).hexdigest()[:16]


def _trapezoid(t: float, duration: float, travel: float) -> float:
    if duration <= 0.0:
        return 0.0
    ramp = 0.1 * duration
    vmax = travel / (duration - ramp)
    if t <= 0.0:
        return 0.0
    if t >= duration:
        return travel
    if t < ramp:
        return 0.5 * (vmax / ramp) * t * t
    if t <= duration - ramp:
        return 0.5 * vmax * ramp + vmax * (t - ramp)
    remaining = duration - t
    return travel - 0.5 * (vmax / ramp) * remaining * remaining


def _sample_times(duration: float, rate: float) -> FloatArray:
    count = int(math.ceil(duration * rate))
    times = np.arange(count + 1, dtype=np.float64) / rate
    times = times[times <= duration + 1e-12]
    if len(times) == 0 or times[-1] < duration - 1e-12:
        times = np.append(times, duration)
    return np.clip(times, 0.0, duration)


def _intent_position(t: float, press_t: float, release_t: float, travel: float) -> float:
    if t <= press_t:
        return 0.0
    if t >= release_t:
        return travel
    return _trapezoid(t - press_t, release_t - press_t, travel)


def _other_positions(
    start: FloatArray, viewport: tuple[int, int], count: int
) -> list[FloatArray]:
    width, height = viewport
    offsets = [
        (150.0, 0.0),
        (250.0, 0.0),
        (-150.0, 0.0),
        (0.0, 150.0),
        (0.0, -150.0),
        (150.0, 150.0),
    ]
    positions: list[FloatArray] = []
    for index in range(count):
        dx, dy = offsets[index % len(offsets)]
        if index >= len(offsets):
            dx += 100.0 * (index // len(offsets))
        point = start + np.array([dx, dy])
        point[0] = np.clip(point[0], OTHER_SIZE_PX, width - OTHER_SIZE_PX)
        point[1] = np.clip(point[1], OTHER_SIZE_PX, height - OTHER_SIZE_PX)
        if np.linalg.norm(point - start) < 100.0:
            point[0] = np.clip(start[0] + 150.0, OTHER_SIZE_PX, width - OTHER_SIZE_PX)
        positions.append(point)
    return positions


def make_drag_trace(
    *,
    travel_px: float = 400.0,
    duration_s: float = 2.0,
    fps: float = 60.0,
    speed_px_s: float = 200.0,
    viewport: tuple[int, int] = (1280, 720),
    start_px: tuple[float, float] = (400.0, 360.0),
    axis: tuple[float, float] = (1.0, 0.0),
    sigma_det: float = 0.3,
    sigma_trk: float = 0.5,
    sigma_rnd: float = 0.5,
    lag_s: float = 0.033,
    n_other_handles: int = 3,
    world_scale_px_per_m: float = 100.0,
    seed: int = 0,
    hover_s: float = 0.4,
    settle_s: float = 0.8,
) -> Trace:
    """Build a complete synthetic hover/drag/settle trace with optional defects."""
    if fps <= 0.0 or settle_s < 0.0 or hover_s < 0.0:
        raise ValueError("fps must be positive and phase durations non-negative")
    axis_array = np.asarray(axis, dtype=np.float64)
    norm = float(np.linalg.norm(axis_array))
    if norm <= 1e-12:
        raise ValueError("axis must be non-zero")
    axis_array = axis_array / norm
    start = np.asarray(start_px, dtype=np.float64)

    drag_duration = travel_px / speed_px_s if speed_px_s > 0.0 else duration_s
    if drag_duration <= 0.0:
        drag_duration = duration_s
    press_t = hover_s
    release_t = press_t + drag_duration
    end_t = release_t + settle_s

    rng = np.random.default_rng(seed)
    sigma_total = math.sqrt(sigma_det**2 + sigma_trk**2 + sigma_rnd**2)
    width, height = viewport

    intent: list[IntentEvent] = []
    for t in _sample_times(hover_s, INTENT_RATE_HZ):
        intent.append(
            IntentEvent(
                t=float(t),
                x=float(start[0] / width),
                y=float(start[1] / height),
                button=Button.none,
                kind=IntentKind.move,
                phase=Phase.hover,
            )
        )
    start_uv = (float(start[0] / width), float(start[1] / height))
    intent.append(
        IntentEvent(
            t=press_t,
            x=start_uv[0],
            y=start_uv[1],
            button=Button.left,
            kind=IntentKind.down,
            phase=Phase.drag,
        )
    )
    for t in _sample_times(drag_duration, INTENT_RATE_HZ)[1:]:
        position = _trapezoid(float(t), drag_duration, travel_px)
        point = start + axis_array * position
        intent.append(
            IntentEvent(
                t=press_t + float(t),
                x=float(point[0] / width),
                y=float(point[1] / height),
                button=Button.left,
                kind=IntentKind.move,
                phase=Phase.drag,
            )
        )
    end_point = start + axis_array * travel_px
    intent.append(
        IntentEvent(
            t=release_t,
            x=float(end_point[0] / width),
            y=float(end_point[1] / height),
            button=Button.none,
            kind=IntentKind.up,
            phase=Phase.drag,
        )
    )
    for t in _sample_times(settle_s, INTENT_RATE_HZ):
        intent.append(
            IntentEvent(
                t=release_t + float(t),
                x=float(end_point[0] / width),
                y=float(end_point[1] / height),
                button=Button.none,
                kind=IntentKind.move,
                phase=Phase.settle,
            )
        )

    frame_times = _sample_times(end_t, fps)
    other_start_positions = _other_positions(start, viewport, n_other_handles)
    target_size = max(OTHER_SIZE_PX, 0.4 * world_scale_px_per_m)
    frames: list[FrameRef] = []
    observations: list[FrameObservations] = []

    for index, t in enumerate(frame_times):
        frames.append(
            FrameRef(t=float(t), index=index, full_path=f"frames/{index:06d}.png")
        )
        progress = _intent_position(float(t) - lag_s, press_t, release_t, travel_px)
        ideal = start + axis_array * progress
        observed = ideal + rng.normal(0.0, sigma_total, size=2)
        observed[0] = np.clip(observed[0], 1.0, width - 1.0)
        observed[1] = np.clip(observed[1], 1.0, height - 1.0)
        if t < press_t:
            state = HandleState.hover
        elif t < release_t:
            state = HandleState.active
        else:
            state = HandleState.default
        half = 0.5 * target_size
        target = Observation(
            id=TARGET_HANDLE_ID,
            uv=(float(observed[0] / width), float(observed[1] / height)),
            confidence=0.95,
            bbox=(
                float((observed[0] - half) / width),
                float((observed[1] - half) / height),
                float((observed[0] + half) / width),
                float((observed[1] + half) / height),
            ),
            handle_class=HandleClass.world_space,
            state=state,
            appearance=_appearance(TARGET_HANDLE_ID, state),
        )
        per_frame = [target]
        for other_index, position in enumerate(other_start_positions):
            handle_id = f"other_{other_index}"
            other_px = position + rng.normal(0.0, sigma_total, size=2)
            other_px[0] = np.clip(other_px[0], 1.0, width - 1.0)
            other_px[1] = np.clip(other_px[1], 1.0, height - 1.0)
            half_other = 0.5 * OTHER_SIZE_PX
            per_frame.append(
                Observation(
                    id=handle_id,
                    uv=(float(other_px[0] / width), float(other_px[1] / height)),
                    confidence=0.9,
                    bbox=(
                        float((other_px[0] - half_other) / width),
                        float((other_px[1] - half_other) / height),
                        float((other_px[0] + half_other) / width),
                        float((other_px[1] + half_other) / height),
                    ),
                    handle_class=HandleClass.screen_space,
                    state=HandleState.default,
                    appearance=_appearance(handle_id, HandleState.default),
                )
            )
        observations.append(
            FrameObservations(
                t=float(t), frame_index=index, observations=per_frame
            )
        )

    sigma_inputs = SigmaInputs(
        sigma_det=sigma_det, sigma_trk=sigma_trk, sigma_rnd=sigma_rnd
    )
    trace = Trace(
        meta=TraceMeta(
            schema_version="1.0",
            run_id=_run_id(seed, travel_px, fps),
            case_id="synthetic",
            created_at="2026-01-01T00:00:00",
            viewport_rect=(0, 0, width, height),
            dpi_scale=1.0,
            monitor_origin=(0, 0),
            color_space="srgb",
            render_profile_id="synthetic-default",
            intent_clock_domain="os_monotonic",
            camera_fingerprint="syntheticcamera0",
            platform="synthetic",
            sigma_inputs=sigma_inputs.to_dict(),
        ),
        frames=frames,
        intent=intent,
        observations=observations,
        phases=PhaseWindows(
            hover=(0.0, press_t),
            drag=(press_t, release_t),
            settle=(release_t, end_t),
            press_t=press_t,
            release_t=release_t,
        ),
        calibration_id="synthetic" if world_scale_px_per_m > 0.0 else None,
    )
    return trace


def trace_to_px_arrays(
    trace: Trace, handle_id: str = TARGET_HANDLE_ID
) -> tuple[FloatArray, FloatArray]:
    """Extract (frame times, pixel positions) for one handle from a trace."""
    width, height = trace.meta.viewport_rect[2:]
    times: list[float] = []
    points: list[tuple[float, float]] = []
    for frame_observation in trace.observations:
        found = next(
            (
                observation
                for observation in frame_observation.observations
                if observation.id == handle_id
            ),
            None,
        )
        times.append(float(frame_observation.t))
        if found is None or found.uv is None:
            points.append((float("nan"), float("nan")))
        else:
            points.append((found.uv[0] * width, found.uv[1] * height))
    return np.asarray(times, dtype=np.float64), np.asarray(points, dtype=np.float64)


def _affine_h(scale: float, viewport: tuple[int, int], perspective: bool) -> FloatArray:
    x0 = 100.0
    y0 = float(viewport[1] - 100)
    if not perspective:
        return np.array(
            [[scale, 0.0, x0], [0.0, -scale, y0], [0.0, 0.0, 1.0]],
            dtype=np.float64,
        )
    return np.array(
        [
            [scale, 0.0, x0],
            [0.0, -scale, y0],
            [0.03, -0.01, 1.0],
        ],
        dtype=np.float64,
    )


def make_calibration(
    viewport: tuple[int, int], scale_px_per_m: float, perspective: bool
) -> CalibrationBundle:
    """Build an analytic wall calibration bundle for synthetic tests."""
    H_true = _affine_h(scale_px_per_m, viewport, perspective)
    world = np.array([[0.0, 0.0], [4.0, 0.0], [4.0, 3.0], [0.0, 3.0]])
    solve_px = apply_h(H_true, world)
    solution = solve_homography(world, solve_px)
    H = solution.H

    holdout_world = np.array([[1.0, 1.0], [2.0, 1.5], [3.0, 2.0]])
    holdout_px = apply_h(H, holdout_world)
    references = [
        ReferencePoint(
            label=f"corner_{index}",
            world_uv=(float(point[0]), float(point[1])),
            px=(float(px[0]), float(px[1])),
            role="solve",
            residual_px=0.0,
            residual_world_m=0.0,
        )
        for index, (point, px) in enumerate(zip(world, solve_px, strict=True))
    ]
    references += [
        ReferencePoint(
            label=f"holdout_{index}",
            world_uv=(float(point[0]), float(point[1])),
            px=(float(px[0]), float(px[1])),
            role="holdout",
            residual_px=0.1,
            residual_world_m=0.1 / scale_px_per_m,
        )
        for index, (point, px) in enumerate(zip(holdout_world, holdout_px, strict=True))
    ]
    all_px = np.vstack([solve_px, holdout_px])

    bottom_a = apply_h(H, np.array([0.0, 0.0]))
    bottom_b = apply_h(H, np.array([4.0, 0.0]))
    bottom_mid = apply_h(H, np.array([2.0, 0.0]))
    direction = bottom_b - bottom_a
    duration = float(direction @ direction)

    def scalar(point: FloatArray) -> float:
        return float((point - bottom_a) @ direction / duration)

    edge_abc = solve_projective_1d(
        [0.0, 0.5, 1.0],
        [scalar(bottom_a), scalar(bottom_mid), scalar(bottom_b)],
    )

    face = FaceCalibrationData(
        face_id="wall_front",
        H=H.tolist(),
        viewport_size=viewport,
        reference_points=references,
        condition_number=solution.condition_number,
        heldout_residual_px_max=0.1,
        heldout_residual_world_max_m=0.1 / scale_px_per_m,
        sigma_p=0.2,
        sigma_H_rel=0.002,
        hull_polygon_px=[tuple(map(float, point)) for point in convex_hull(all_px)],
        sigma_map=build_sigma_map(H, all_px, sigma_px=0.2),
        edges_1d=[
            Edge1DData(
                edge_id="bottom",
                a_world=(0.0, 0.0),
                b_world=(4.0, 0.0),
                abc=edge_abc,
            )
        ],
        validity="full",
        gate_failures=[],
    )
    return CalibrationBundle(
        faces=[face],
        camera_fingerprint="syntheticcamera0",
        reference_frame_path="calibration/reference.png",
        calibration_timestamp="2026-01-01T00:00:00",
        hardware_fingerprint="synthetichardware",
    )

