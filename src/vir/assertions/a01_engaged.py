"""A1: the handle engages after press (displacement AND active state)."""

from __future__ import annotations

import numpy as np

from vir.assertions import (
    PredicateContext,
    active_baseline_available,
    observation_px,
    target_observations,
)
from vir.contracts.observation import HandleState
from vir.contracts.project import HandleSpec
from vir.contracts.results import PredicateResult, Status
from vir.contracts.trace import Trace
from vir.tolerance.derive import ToleranceRow

WINDOW_S = 0.25


def evaluate(
    trace: Trace,
    spec: HandleSpec,
    row: ToleranceRow,
    calib: object | None,
    ctx: PredicateContext,
) -> PredicateResult:
    """Check that the handle moves after press and reaches the active state."""
    del calib
    if not active_baseline_available(ctx):
        return PredicateResult(
            predicate="A1",
            status=Status.SKIPPED,
            value=0.0,
            tau=row.tau,
            mdr=row.mdr,
            sigma=row.sigma_value,
            feasible=row.feasible,
            reason="missing_active_baseline",
        )

    start = trace.phases.press_t
    end = min(start + WINDOW_S, trace.phases.release_t)
    series = target_observations(trace, spec.handle_id)
    if not series:
        return PredicateResult(
            predicate="A1",
            status=Status.FAIL,
            value=0.0,
            tau=row.tau,
            mdr=row.mdr,
            sigma=row.sigma_value,
            feasible=row.feasible,
            reason="no_observations",
        )

    press_point = None
    for t, observation in series:
        if t < start:
            continue
        point = observation_px(observation, ctx.viewport_size) if observation else None
        if point is not None:
            press_point = point
        break
    if press_point is None:
        for _, observation in series:
            if observation is None:
                continue
            point = observation_px(observation, ctx.viewport_size)
            if point is not None:
                press_point = point
                break
    if press_point is None:
        return PredicateResult(
            predicate="A1",
            status=Status.FAIL,
            value=0.0,
            tau=row.tau,
            mdr=row.mdr,
            sigma=row.sigma_value,
            feasible=row.feasible,
            reason="handle_lost",
        )

    displacement = 0.0
    active = False
    notes: list[str] = []
    for t, observation in series:
        if not (start <= t <= end):
            continue
        if observation is None or observation.state is HandleState.missing:
            notes.append("handle_lost")
            continue
        point = observation_px(observation, ctx.viewport_size)
        if point is not None:
            displacement = max(displacement, float(np.linalg.norm(point - press_point)))
        if observation.state is HandleState.active:
            active = True

    status = Status.PASS if displacement > float(row.tau) and active else Status.FAIL
    if not active:
        notes.append("no_active_state")
    if displacement <= float(row.tau):
        notes.append("insufficient_displacement")
    return PredicateResult(
        predicate="A1",
        status=status,
        value=displacement,
        tau=row.tau,
        mdr=row.mdr,
        sigma=row.sigma_value,
        feasible=row.feasible,
        notes=notes,
    )
