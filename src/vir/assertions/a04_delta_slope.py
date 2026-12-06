"""A4: observed displacement slope against intent displacement (gain check)."""

from __future__ import annotations

import numpy as np

from vir.assertions import PredicateContext, observation_px, target_observations
from vir.contracts.observation import HandleState
from vir.contracts.project import HandleSpec
from vir.contracts.results import PredicateResult, Status
from vir.contracts.trace import Trace
from vir.stats.lag import estimate_lag
from vir.stats.ols import ols_slope
from vir.stats.resample import resample_intent
from vir.tolerance.derive import ToleranceRow

MIN_TRAVEL_PX = 300.0
MIN_SAMPLES = 40
MIN_TAU = 0.04


def _skip(row: ToleranceRow, reason: str, notes: list[str] | None = None) -> PredicateResult:
    return PredicateResult(
        predicate="A4",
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
    calib: object | None,
    ctx: PredicateContext,
) -> PredicateResult:
    """Regress observed vs intent displacement along the drag axis."""
    del calib
    if trace.meta.intent_clock_domain != "os_monotonic":
        return _skip(row, "clock_domain_mismatch", ["clock_domain_mismatch"])

    series = target_observations(trace, spec.handle_id, "drag")
    times: list[float] = []
    points: list[np.ndarray] = []
    for frame_time, observation in series:
        if observation is None or observation.state is HandleState.missing:
            return PredicateResult(
                predicate="A4",
                status=Status.FAIL,
                value=0.0,
                tau=row.tau,
                mdr=row.mdr,
                sigma=row.sigma_value,
                feasible=row.feasible,
                reason="handle_lost",
            )
        if observation.state is not HandleState.active:
            continue
        point = observation_px(observation, ctx.viewport_size)
        if point is None:
            continue
        times.append(frame_time)
        points.append(point)

    if len(times) < MIN_SAMPLES:
        return _skip(row, "insufficient_travel", [f"samples={len(times)}"])
    t = np.asarray(times, dtype=np.float64)
    h_px = np.asarray(points, dtype=np.float64)
    c_px = resample_intent(trace.intent, t) * np.array(ctx.viewport_size, dtype=np.float64)

    direction = c_px[-1] - c_px[0]
    travel_px = float(np.linalg.norm(direction))
    if travel_px < MIN_TRAVEL_PX:
        return _skip(row, "insufficient_travel", [f"travel_px={travel_px:.1f}"])
    axis = direction / travel_px

    lag = estimate_lag(h_px, c_px, t, drag_axis=axis)
    c_aligned = resample_intent(trace.intent, t - lag.delta_s) * np.array(
        ctx.viewport_size, dtype=np.float64
    )
    x = (c_aligned - c_aligned[0]) @ axis
    y = (h_px - h_px[0]) @ axis
    slope, standard_error = ols_slope(x, y)
    tau = max(MIN_TAU, float(row.k) * standard_error)
    deviation = abs(slope - 1.0)
    status = Status.FAIL if deviation >= tau else Status.PASS
    return PredicateResult(
        predicate="A4",
        status=status,
        value=slope,
        tau=tau,
        mdr=row.mdr,
        sigma=standard_error,
        feasible=row.feasible,
        notes=[
            f"slope={slope:.6f}",
            f"deviation={deviation:.6f}",
            f"delta_ms={lag.delta_s * 1000.0:.3f}",
        ],
    )
