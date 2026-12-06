"""A13: the handle comes to rest after release."""

from __future__ import annotations

import numpy as np

from vir.assertions import PredicateContext, observation_px, phase_frames
from vir.contracts.observation import HandleState
from vir.contracts.project import HandleSpec
from vir.contracts.results import PredicateResult, Status
from vir.contracts.trace import Trace
from vir.stats.ols import ols_slope
from vir.tolerance.derive import ToleranceRow
from vir.tolerance.verdict import tier_multi

SETTLE_WINDOW_S = 0.5
MIN_FRAMES = 3


def _skip(row: ToleranceRow, reason: str, notes: list[str] | None = None) -> PredicateResult:
    return PredicateResult(
        predicate="A13",
        status=Status.SKIPPED,
        value={"disp": 0.0, "trend": 0.0},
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
    calib: object | None,
    ctx: PredicateContext,
) -> PredicateResult:
    """Check pairwise displacement and OLS drift in the final settle window."""
    settle_start, settle_end = trace.phases.settle
    if settle_end - settle_start < SETTLE_WINDOW_S:
        return _skip(row, "short_window", [f"settle_s={settle_end - settle_start:.3f}"])

    window_start = settle_end - SETTLE_WINDOW_S
    times: list[float] = []
    points: list[np.ndarray] = []
    for frame in phase_frames(trace, "settle"):
        if frame.t < window_start - 1e-12:
            continue
        match = next(
            (observation for observation in frame.observations if observation.id == spec.handle_id),
            None,
        )
        if match is None or match.state is HandleState.missing:
            continue
        point = observation_px(match, ctx.viewport_size)
        if point is not None:
            times.append(frame.t)
            points.append(point)
    if len(points) < MIN_FRAMES:
        return _skip(row, "short_window", [f"frames={len(points)}"])

    t = np.asarray(times, dtype=np.float64)
    h = np.asarray(points, dtype=np.float64)
    deltas = h[:, None, :] - h[None, :, :]
    disp = float(np.max(np.linalg.norm(deltas, axis=-1)))
    slope_x, _ = ols_slope(t, h[:, 0])
    slope_y, _ = ols_slope(t, h[:, 1])
    trend = max(abs(float(slope_x)), abs(float(slope_y)))
    values = {"disp": disp, "trend": trend}
    taus = row.tau
    if not isinstance(taus, dict):
        taus = {"disp": taus, "trend": 2.0}
    status = tier_multi(values, taus)
    return PredicateResult(
        predicate="A13",
        status=status,
        value=values,
        tau=row.tau,
        mdr=row.mdr,
        sigma=row.sigma_value,
        feasible=row.feasible,
        notes=[f"frames={len(points)}", f"window_s={SETTLE_WINDOW_S}"],
    )
