"""A9: at a declared limit the handle saturates without overshoot."""

from __future__ import annotations

import numpy as np

from vir.assertions import PredicateContext, observation_px, target_observations
from vir.contracts.calibration import FaceCalibrationData
from vir.contracts.observation import HandleState
from vir.contracts.project import HandleSpec
from vir.contracts.results import PredicateResult, Status
from vir.contracts.trace import Trace
from vir.geometry.face import FaceCalibration
from vir.stats.resample import resample_intent
from vir.tolerance.derive import ToleranceRow
from vir.tolerance.verdict import tier_multi

CONFIRM_FRAMES = 3
MIN_INTENT_STEP_PX = 2.0


def _skip(row: ToleranceRow, reason: str, notes: list[str] | None = None) -> PredicateResult:
    return PredicateResult(
        predicate="A9",
        status=Status.SKIPPED,
        value={"extreme": 0.0, "increment": 0.0},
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
    """Verify saturation at a declared limit, including extreme and increment."""
    if spec.limit_min_m is None and spec.limit_max_m is None:
        return _skip(row, "spec_unconfirmed", ["spec_unconfirmed"])
    if calib is None:
        result = _skip(row, "geometry_unavailable", ["geometry_unavailable"])
        result.feasible = False
        return result
    face = calib if isinstance(calib, FaceCalibration) else FaceCalibration.from_data(calib)
    if face.data.validity != "full":
        result = _skip(row, "geometry_unavailable", ["geometry_unavailable"])
        result.feasible = False
        return result

    series = target_observations(trace, spec.handle_id, "drag")
    times: list[float] = []
    pixels: list[np.ndarray] = []
    for frame_time, observation in series:
        if observation is None or observation.state is HandleState.missing:
            continue
        if observation.state is not HandleState.active:
            continue
        point = observation_px(observation, ctx.viewport_size)
        if point is not None:
            times.append(frame_time)
            pixels.append(point)
    if len(pixels) < CONFIRM_FRAMES:
        return _skip(row, "limit_not_reached", ["insufficient_frames"])
    t = np.asarray(times, dtype=np.float64)
    h_px = np.asarray(pixels, dtype=np.float64)
    world = np.asarray([face.px_to_world(point) for point in h_px])
    axis = np.asarray(spec.drag_axis_world, dtype=np.float64)
    along = world @ axis

    c_px = resample_intent(trace.intent, t) * np.array(ctx.viewport_size, dtype=np.float64)
    intent_steps = np.linalg.norm(np.diff(c_px, axis=0), axis=1)
    observed_steps = np.abs(np.diff(along))

    limit: float | None = None
    intent_end = float(face.px_to_world(c_px[-1]) @ axis)
    if spec.limit_max_m is not None and intent_end >= spec.limit_max_m:
        limit = float(spec.limit_max_m)
    elif spec.limit_min_m is not None and intent_end <= spec.limit_min_m:
        limit = float(spec.limit_min_m)
    if limit is None:
        return _skip(row, "limit_not_reached", ["intent_never_crossed_limit"])

    sigma_w = float(row.sigma_value)
    confirmed_index: int | None = None
    for index in range(len(observed_steps) - CONFIRM_FRAMES + 1):
        window = observed_steps[index : index + CONFIRM_FRAMES]
        if np.all(window <= sigma_w) and np.all(
            intent_steps[index : index + CONFIRM_FRAMES] >= MIN_INTENT_STEP_PX
        ):
            confirmed_index = index + 1
            break
    if confirmed_index is None:
        return _skip(row, "limit_not_reached", ["no_stable_saturation"])

    saturated = along[confirmed_index:]
    extreme = float(np.max(np.abs(saturated - limit))) if len(saturated) else 0.0
    increment = float(np.max(np.abs(np.diff(saturated)))) if len(saturated) > 1 else 0.0
    values = {"extreme": extreme, "increment": increment}
    tau_extreme = float(row.tau)
    tau_increment = float(row.k) * sigma_w
    taus = {"extreme": tau_extreme, "increment": tau_increment}
    status = tier_multi(values, taus)
    return PredicateResult(
        predicate="A9",
        status=status,
        value=values,
        tau=row.tau,
        mdr=row.mdr,
        sigma=sigma_w,
        feasible=row.feasible,
        notes=[f"limit={limit:.4f}m", f"confirmed_at={confirmed_index}"],
    )
