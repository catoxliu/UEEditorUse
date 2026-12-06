"""Fault injection transforms over synthetic traces (SPEC §5.9.2).

Every function deep-copies the trace and leaves the input untouched.
"""

from __future__ import annotations

import numpy as np

from vir.contracts.observation import Observation
from vir.contracts.trace import FrameObservations, Trace

PhaseName = str
VALID_PHASES = {"hover", "drag", "settle", "all"}


def _window(trace: Trace, phase: PhaseName) -> tuple[float, float]:
    if phase == "all":
        return (float("-inf"), float("inf"))
    if phase not in VALID_PHASES:
        raise ValueError(f"unknown phase {phase!r}")
    return getattr(trace.phases, phase)


def _viewport(trace: Trace) -> tuple[int, int]:
    width, height = trace.meta.viewport_rect[2:]
    return int(width), int(height)


def _find(trace: Trace, handle_id: str, phase: PhaseName) -> list[Observation]:
    start, end = _window(trace, phase)
    found: list[Observation] = []
    for frame in trace.observations:
        if not (start <= frame.t <= end):
            continue
        for observation in frame.observations:
            if observation.id == handle_id:
                found.append(observation)
    return found


def _px(observation: Observation, viewport: tuple[int, int]) -> np.ndarray | None:
    if observation.uv is None:
        return None
    return np.array(
        [observation.uv[0] * viewport[0], observation.uv[1] * viewport[1]],
        dtype=np.float64,
    )


def _set_px(
    observation: Observation,
    point: np.ndarray,
    viewport: tuple[int, int],
    old_point: np.ndarray | None = None,
) -> None:
    width, height = viewport
    observation.uv = (float(point[0] / width), float(point[1] / height))
    if observation.bbox is None:
        return
    x0, y0, x1, y1 = observation.bbox
    if old_point is None:
        half_width = 0.5 * (x1 - x0)
        half_height = 0.5 * (y1 - y0)
        center_x = point[0] / width
        center_y = point[1] / height
        observation.bbox = (
            center_x - half_width,
            center_y - half_height,
            center_x + half_width,
            center_y + half_height,
        )
    else:
        dx = (point[0] - old_point[0]) / width
        dy = (point[1] - old_point[1]) / height
        observation.bbox = (x0 + dx, y0 + dy, x1 + dx, y1 + dy)


def _translate(trace: Trace, handle_id: str, delta: np.ndarray, phase: PhaseName) -> Trace:
    result = trace.model_copy(deep=True)
    viewport = _viewport(result)
    for observation in _find(result, handle_id, phase):
        point = _px(observation, viewport)
        if point is None:
            continue
        _set_px(observation, point + delta, viewport, point)
    return result


def shift_handle(
    trace: Trace,
    handle_id: str,
    dx_px: float,
    dy_px: float = 0.0,
    phase: PhaseName = "drag",
) -> Trace:
    """Translate a handle's observations within one phase."""
    return _translate(trace, handle_id, np.array([dx_px, dy_px], dtype=np.float64), phase)


def scale_response(
    trace: Trace, handle_id: str, factor: float, phase: PhaseName = "drag"
) -> Trace:
    """Scale drag displacement around the first drag-phase observation."""
    result = trace.model_copy(deep=True)
    viewport = _viewport(result)
    observations = _find(result, handle_id, phase)
    if not observations:
        return result
    start = _px(observations[0], viewport)
    if start is None:
        return result
    for observation in observations:
        point = _px(observation, viewport)
        if point is None:
            continue
        scaled = start + factor * (point - start)
        _set_px(observation, scaled, viewport, point)
    return result


def delay_handle(trace: Trace, handle_id: str, delay_s: float) -> Trace:
    """Delay observations by interpolating the handle's position history."""
    result = trace.model_copy(deep=True)
    viewport = _viewport(result)
    frames: list[FrameObservations] = []
    observations: list[Observation] = []
    for frame in result.observations:
        match = next(
            (observation for observation in frame.observations if observation.id == handle_id),
            None,
        )
        frames.append(frame)
        if match is not None:
            observations.append(match)
    if not observations:
        return result
    times = np.array([frame.t for frame in frames], dtype=np.float64)
    positions = np.array(
        [
            _px(observation, viewport)
            if _px(observation, viewport) is not None
            else [np.nan, np.nan]
            for observation in observations
        ],
        dtype=np.float64,
    )
    valid = ~np.isnan(positions[:, 0])
    if valid.sum() < 2:
        return result
    for index, observation in enumerate(observations):
        point = _px(observation, viewport)
        if point is None:
            continue
        shifted = np.array(
            [
                np.interp(times[index] - delay_s, times[valid], positions[valid, 0]),
                np.interp(times[index] - delay_s, times[valid], positions[valid, 1]),
            ],
            dtype=np.float64,
        )
        _set_px(observation, shifted, viewport, point)
    return result


def spike_frame(trace: Trace, handle_id: str, frame_index: int, dx_px: float) -> Trace:
    """Displace one handle observation at one frame index."""
    result = trace.model_copy(deep=True)
    viewport = _viewport(result)
    for frame in result.observations:
        if frame.frame_index != frame_index:
            continue
        for observation in frame.observations:
            if observation.id != handle_id:
                continue
            point = _px(observation, viewport)
            if point is not None:
                _set_px(observation, point + np.array([dx_px, 0.0]), viewport, point)
    return result


def cross_axis(trace: Trace, handle_id: str, dy_px: float) -> Trace:
    """Add a cross-axis displacement during the drag phase."""
    return _translate(trace, handle_id, np.array([0.0, dy_px]), "drag")


def move_other(trace: Trace, other_id: str, dx_px: float) -> Trace:
    """Move another handle during the drag phase."""
    return _translate(trace, other_id, np.array([dx_px, 0.0]), "drag")


def rebound_tail(trace: Trace, handle_id: str, rate_px_s: float) -> Trace:
    """Linearly slide the handle back from its release position during settle."""
    result = trace.model_copy(deep=True)
    viewport = _viewport(result)
    drag = _find(result, handle_id, "drag")
    settle = _find(result, handle_id, "settle")
    if not drag or not settle:
        return result
    release_point = _px(drag[-1], viewport)
    start_point = _px(drag[0], viewport)
    if release_point is None or start_point is None:
        return result
    direction = release_point - start_point
    norm = float(np.linalg.norm(direction))
    if norm <= 1e-12:
        return result
    direction = direction / norm
    for observation, frame in zip(settle, _settle_frames(result, handle_id), strict=True):
        elapsed = max(0.0, frame.t - result.phases.release_t)
        point = release_point - direction * rate_px_s * elapsed
        _set_px(observation, point, viewport)
    return result


def _settle_frames(trace: Trace, handle_id: str) -> list[FrameObservations]:
    start, end = trace.phases.settle
    frames: list[FrameObservations] = []
    for frame in trace.observations:
        if start <= frame.t <= end and any(o.id == handle_id for o in frame.observations):
            frames.append(frame)
    return frames


def quantize_snap(trace: Trace, handle_id: str, step_px: float) -> Trace:
    """Snap handle observations to a pixel grid of the given step."""
    if step_px <= 0.0:
        raise ValueError("step_px must be positive")
    result = trace.model_copy(deep=True)
    viewport = _viewport(result)
    for observation in _find(result, handle_id, "all"):
        point = _px(observation, viewport)
        if point is None:
            continue
        snapped = np.round(point / step_px) * step_px
        _set_px(observation, snapped, viewport, point)
    return result
