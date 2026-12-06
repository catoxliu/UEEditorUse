"""A11: on-screen handle size matches the expected world-space size."""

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

MIN_OBSERVED_SIZE_PX = 30.0


def _skip(row: ToleranceRow, reason: str, notes: list[str] | None = None) -> PredicateResult:
    return PredicateResult(
        predicate="A11",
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
    """Compare hover-state bbox size with expected size times local scale."""
    if spec.expected_screen_size_m is None:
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

    widths: list[float] = []
    centers: list[np.ndarray] = []
    for frame in phase_frames(trace, "hover"):
        if frame.t >= trace.phases.press_t:
            continue
        match = next(
            (observation for observation in frame.observations if observation.id == spec.handle_id),
            None,
        )
        if match is None or match.state is HandleState.missing or match.bbox is None:
            continue
        width, height = ctx.viewport_size
        x0, y0, x1, y1 = match.bbox
        widths.append(max((x1 - x0) * width, (y1 - y0) * height))
        point = observation_px(match, ctx.viewport_size)
        if point is not None:
            centers.append(point)
    if not widths or not centers:
        return _skip(row, "insufficient_frames", ["insufficient_frames"])
    l_obs = float(np.median(widths))
    if l_obs < MIN_OBSERVED_SIZE_PX:
        return _skip(row, "too_small", [f"L_obs={l_obs:.2f}px"])

    center = np.median(np.asarray(centers, dtype=np.float64), axis=0)
    world = face.px_to_world(center)
    scale = float(face.local_scale(world))
    l_exp = float(spec.expected_screen_size_m) * scale
    if l_exp <= 0.0:
        return _skip(row, "spec_unconfirmed", ["non_positive_expected_size"])
    ratio = l_obs / l_exp
    deviation = abs(ratio - 1.0)
    status = tier(deviation, float(row.tau))
    return PredicateResult(
        predicate="A11",
        status=status,
        value=l_obs,
        tau=row.tau,
        mdr=row.mdr,
        sigma=row.sigma_value,
        feasible=row.feasible,
        notes=[
            f"L_obs={l_obs:.3f}px",
            f"L_exp={l_exp:.3f}px",
            f"ratio={ratio:.4f}",
        ],
    )
