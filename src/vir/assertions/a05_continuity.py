"""A5: no frame-to-frame jump beyond the intent-implied motion."""

from __future__ import annotations

import numpy as np

from vir.assertions import PredicateContext, observation_px, target_observations
from vir.contracts.observation import HandleState
from vir.contracts.project import HandleSpec
from vir.contracts.results import PredicateResult, Status
from vir.contracts.trace import Trace
from vir.stats.lag import estimate_lag
from vir.stats.resample import resample_intent
from vir.tolerance.derive import ToleranceRow
from vir.tolerance.verdict import tier


def evaluate(
    trace: Trace,
    spec: HandleSpec,
    row: ToleranceRow,
    calib: object | None,
    ctx: PredicateContext,
) -> PredicateResult:
    """Measure the largest observed step beyond the intent's own step."""
    del calib
    series = target_observations(trace, spec.handle_id, "drag")
    times: list[float] = []
    points: list[np.ndarray] = []
    for frame_time, observation in series:
        if observation is None or observation.state is HandleState.missing:
            continue
        if observation.state is not HandleState.active:
            continue
        point = observation_px(observation, ctx.viewport_size)
        if point is not None:
            times.append(frame_time)
            points.append(point)

    if len(points) < 2:
        return PredicateResult(
            predicate="A5",
            status=Status.SKIPPED,
            value=0.0,
            tau=row.tau,
            mdr=row.mdr,
            sigma=row.sigma_value,
            feasible=row.feasible,
            reason="insufficient_frames",
        )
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

    observed_steps = np.linalg.norm(np.diff(h_px, axis=0), axis=1)
    intent_steps = np.linalg.norm(np.diff(c_aligned, axis=0), axis=1)
    excess = observed_steps - intent_steps
    max_excess = float(np.max(np.maximum(excess, 0.0)))
    status = tier(max_excess, float(row.tau))
    return PredicateResult(
        predicate="A5",
        status=status,
        value=max_excess,
        tau=row.tau,
        mdr=row.mdr,
        sigma=row.sigma_value,
        feasible=row.feasible,
        notes=[f"frames={len(points)}", f"delta_ms={lag.delta_s * 1000.0:.3f}"],
    )
