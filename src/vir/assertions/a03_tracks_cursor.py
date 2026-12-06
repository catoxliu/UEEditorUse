"""A3: observations track the cursor trajectory after lag alignment."""

from __future__ import annotations

import numpy as np

from vir.assertions import PredicateContext, observation_px, target_observations
from vir.contracts.observation import HandleState
from vir.contracts.project import HandleSpec
from vir.contracts.results import PredicateResult, Status
from vir.contracts.trace import Trace
from vir.stats.lag import estimate_lag
from vir.stats.resample import resample_intent
from vir.stats.robust import max_abs, p50, p95
from vir.tolerance.derive import ToleranceRow

MIN_DRAG_FRAMES = 20
MAX_ACCEPTED_LAG_S = 0.065


def _skip(row: ToleranceRow, reason: str, notes: list[str] | None = None) -> PredicateResult:
    return PredicateResult(
        predicate="A3",
        status=Status.SKIPPED,
        value={"p50": 0.0, "p95": 0.0, "max": 0.0, "delta_ms": 0.0},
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
    """Fit the lag, then compare p50/p95/max residuals against the tau set."""
    del calib
    if trace.meta.intent_clock_domain != "os_monotonic":
        return _skip(row, "clock_domain_mismatch", ["clock_domain_mismatch"])

    series = target_observations(trace, spec.handle_id, "drag")
    if len(series) < MIN_DRAG_FRAMES:
        return _skip(row, "insufficient_drag_frames", [f"frames={len(series)}"])

    times: list[float] = []
    points: list[np.ndarray] = []
    for frame_time, observation in series:
        if observation is None or observation.state is HandleState.missing:
            return PredicateResult(
                predicate="A3",
                status=Status.FAIL,
                value={"p50": 0.0, "p95": 0.0, "max": 0.0, "delta_ms": 0.0},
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

    if len(times) < MIN_DRAG_FRAMES:
        return _skip(row, "insufficient_active_frames", [f"active_frames={len(times)}"])
    t = np.asarray(times, dtype=np.float64)
    h_px = np.asarray(points, dtype=np.float64)
    c_px = resample_intent(trace.intent, t) * np.array(ctx.viewport_size, dtype=np.float64)

    direction = c_px[-1] - c_px[0]
    if np.linalg.norm(direction) <= 1e-12:
        direction = np.array([1.0, 0.0])
    lag = estimate_lag(h_px, c_px, t, drag_axis=direction)
    c_aligned = resample_intent(trace.intent, t - lag.delta_s) * np.array(
        ctx.viewport_size, dtype=np.float64
    )
    residual = np.linalg.norm(h_px - c_aligned, axis=1)

    values = {"p50": p50(residual), "p95": p95(residual), "max": max_abs(residual)}
    taus = row.tau
    if not isinstance(taus, dict):
        taus = {"p50": taus, "p95": taus, "max": taus}
    excessive_lag = lag.delta_s > MAX_ACCEPTED_LAG_S
    hard_fail = (
        values["p95"] >= float(taus["p95"])
        or values["max"] >= float(taus["max"])
        or values["p50"] >= float(taus["p50"]) + float(row.sigma_value)
    )
    status = Status.FAIL if hard_fail or excessive_lag else Status.PASS
    delta_ms = lag.delta_s * 1000.0
    notes = [
        f"delta_ms={delta_ms:.3f}",
        f"uniform_segment={lag.uniform_segment}",
    ]
    if excessive_lag:
        notes.append("excessive_lag")
    return PredicateResult(
        predicate="A3",
        status=status,
        value={**values, "delta_ms": delta_ms},
        tau=row.tau,
        mdr=row.mdr,
        sigma=row.sigma_value,
        feasible=row.feasible,
        notes=notes,
    )
