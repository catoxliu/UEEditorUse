"""A8: drag displacement stays on the declared world axis."""

from __future__ import annotations

import numpy as np

from vir.assertions import PredicateContext, observation_px, target_observations
from vir.contracts.calibration import FaceCalibrationData
from vir.contracts.observation import HandleState
from vir.contracts.project import HandleSpec
from vir.contracts.results import PredicateResult, Status
from vir.contracts.trace import Trace
from vir.geometry.face import FaceCalibration
from vir.tolerance.derive import ToleranceRow
from vir.tolerance.verdict import tier


def _skip(row: ToleranceRow, reason: str, notes: list[str] | None = None) -> PredicateResult:
    return PredicateResult(
        predicate="A8",
        status=Status.SKIPPED,
        value=0.0,
        tau=row.tau,
        mdr=row.mdr,
        sigma=row.sigma_value,
        feasible=row.feasible,
        reason=reason,
        notes=notes or [],
    )


def evaluate(
    trace: Trace,
    spec: HandleSpec,
    row: ToleranceRow,
    calib: FaceCalibration | FaceCalibrationData | None,
    ctx: PredicateContext,
) -> PredicateResult:
    """Measure the maximum world-space displacement orthogonal to the drag axis."""
    if calib is None:
        result = _skip(row, "geometry_unavailable", ["geometry_unavailable"])
        result.feasible = False
        return result
    face = calib if isinstance(calib, FaceCalibration) else FaceCalibration.from_data(calib)
    if face.data.validity != "full":
        return _skip(
            row,
            "geometry_unavailable",
            ["geometry_unavailable", f"validity={face.data.validity}"],
        )
    baseline: np.ndarray | None = None
    for frame_time, observation in target_observations(trace, spec.handle_id, "hover"):
        if frame_time >= trace.phases.press_t:
            continue
        if observation is None or observation.state is HandleState.missing:
            continue
        point = observation_px(observation, ctx.viewport_size)
        if point is not None:
            baseline = face.px_to_world(point)

    series = target_observations(trace, spec.handle_id, "drag")
    world_points: list[np.ndarray] = []
    first_px: np.ndarray | None = None
    for _, observation in series:
        if observation is None or observation.state is HandleState.missing:
            continue
        if observation.state is not HandleState.active:
            continue
        point = observation_px(observation, ctx.viewport_size)
        if point is not None:
            if first_px is None:
                first_px = point
            world_points.append(face.px_to_world(point))
    if len(world_points) < 2:
        return _skip(row, "insufficient_frames")
    if first_px is not None and bool(face.is_extrapolated(first_px)):
        return _skip(row, "extrapolated", ["extrapolated"])
    world = np.asarray(world_points, dtype=np.float64)
    if baseline is None:
        baseline = world[0]
    axis = np.asarray(spec.drag_axis_world, dtype=np.float64)
    orthogonal = np.array([-axis[1], axis[0]], dtype=np.float64)
    displacement = world - baseline
    cross = np.abs(displacement @ orthogonal)
    maximum = float(cross.max())
    status = tier(maximum, float(row.tau))
    return PredicateResult(
        predicate="A8",
        status=status,
        value=maximum,
        tau=row.tau,
        mdr=row.mdr,
        sigma=row.sigma_value,
        feasible=row.feasible,
        notes=[f"frames={len(world)}", f"axis=({axis[0]:.3f},{axis[1]:.3f})"],
    )
