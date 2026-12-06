"""A10: world-space metric displacement matches the declared spec delta."""

from __future__ import annotations

import numpy as np

from vir.assertions import PredicateContext, observation_px, phase_frames
from vir.contracts.calibration import FaceCalibrationData
from vir.contracts.observation import HandleState
from vir.contracts.project import HandleSpec
from vir.contracts.results import PredicateResult, Status
from vir.contracts.trace import Trace
from vir.geometry.face import FaceCalibration
from vir.tolerance.derive import ToleranceRow
from vir.tolerance.verdict import tier

WINDOW_FRAMES = 5


def _skip(row: ToleranceRow, reason: str, notes: list[str] | None = None) -> PredicateResult:
    return PredicateResult(
        predicate="A10",
        status=Status.SKIPPED,
        value=0.0,
        tau=row.tau,
        mdr=row.mdr,
        sigma=row.sigma_value,
        feasible=row.feasible,
        reason=reason,
        notes=notes or [],
    )


def _mean_world(
    frames, handle_id: str, viewport_size: tuple[int, int], face: FaceCalibration
) -> np.ndarray | None:
    points: list[np.ndarray] = []
    for frame in reversed(frames):
        match = next(
            (observation for observation in frame.observations if observation.id == handle_id),
            None,
        )
        if match is None or match.state is HandleState.missing:
            continue
        point = observation_px(match, viewport_size)
        if point is None:
            continue
        points.append(face.px_to_world(point))
        if len(points) == WINDOW_FRAMES:
            break
    if len(points) < WINDOW_FRAMES:
        return None
    return np.mean(np.asarray(points, dtype=np.float64), axis=0)


def evaluate(
    trace: Trace,
    spec: HandleSpec,
    row: ToleranceRow,
    calib: FaceCalibration | FaceCalibrationData | None,
    ctx: PredicateContext,
) -> PredicateResult:
    """Compare settle-end world displacement with delta_spec_m."""
    if spec.delta_spec_m is None:
        return _skip(row, "spec_unconfirmed", ["spec_unconfirmed"])
    if spec.snap_step_m is not None:
        return _skip(row, "snap_active", ["snap_active"])
    if calib is None:
        result = _skip(row, "geometry_unavailable", ["geometry_unavailable"])
        result.feasible = False
        return result
    face = calib if isinstance(calib, FaceCalibration) else FaceCalibration.from_data(calib)
    if face.data.validity != "full":
        result = _skip(row, "geometry_unavailable", ["geometry_unavailable"])
        result.feasible = False
        return result

    hover = [frame for frame in phase_frames(trace, "hover") if frame.t < trace.phases.press_t]
    settle = phase_frames(trace, "settle")
    before = _mean_world(hover, spec.handle_id, ctx.viewport_size, face)
    after = _mean_world(settle, spec.handle_id, ctx.viewport_size, face)
    if before is None or after is None:
        return _skip(row, "insufficient_frames", ["insufficient_frames"])

    axis = np.asarray(spec.drag_axis_world, dtype=np.float64)
    delta = float((after - before) @ axis)
    deviation = abs(delta - float(spec.delta_spec_m))
    status = tier(deviation, float(row.tau))
    return PredicateResult(
        predicate="A10",
        status=status,
        value=delta,
        tau=row.tau,
        mdr=row.mdr,
        sigma=row.sigma_value,
        feasible=row.feasible,
        notes=[
            f"delta_w={delta:.6f}",
            f"deviation={deviation:.6f}",
            f"delta_spec={float(spec.delta_spec_m):.6f}",
        ],
    )
