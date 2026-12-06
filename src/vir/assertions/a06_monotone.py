"""A6: drag motion along the axis never reverses beyond tolerance."""

from __future__ import annotations

import numpy as np

from vir.assertions import PredicateContext, observation_px, target_observations
from vir.contracts.observation import HandleState
from vir.contracts.project import HandleSpec
from vir.contracts.results import PredicateResult, Status
from vir.contracts.trace import Trace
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
    """Sum the backward component of observed axis motion during drag."""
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
            predicate="A6",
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
    norm = float(np.linalg.norm(direction))
    if norm <= 1e-12:
        direction = np.array([1.0, 0.0])
    else:
        direction = direction / norm
    projected = h_px @ direction
    steps = np.diff(projected)
    reverse_total = float(np.sum(np.maximum(-steps, 0.0)))
    status = tier(reverse_total, float(row.tau))
    return PredicateResult(
        predicate="A6",
        status=status,
        value=reverse_total,
        tau=row.tau,
        mdr=row.mdr,
        sigma=row.sigma_value,
        feasible=row.feasible,
        notes=[f"frames={len(points)}"],
    )
