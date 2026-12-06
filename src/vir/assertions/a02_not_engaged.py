"""A2: a negative case passes when the handle does not respond (ADR-8)."""

from __future__ import annotations

import numpy as np

from vir.assertions import PredicateContext, observation_px, target_observations
from vir.contracts.observation import HandleState
from vir.contracts.project import HandleSpec
from vir.contracts.results import PredicateResult, Status
from vir.contracts.trace import Trace
from vir.tolerance.derive import ToleranceRow


def evaluate(
    trace: Trace,
    spec: HandleSpec,
    row: ToleranceRow,
    calib: object | None,
    ctx: PredicateContext,
) -> PredicateResult:
    """Check that the handle neither moves nor becomes active during drag."""
    del calib
    series = target_observations(trace, spec.handle_id, "drag")
    if not series:
        return PredicateResult(
            predicate="A2",
            status=Status.FAIL,
            value=0.0,
            tau=row.tau,
            mdr=row.mdr,
            sigma=row.sigma_value,
            feasible=row.feasible,
            reason="no_observations",
        )

    first_point = None
    for _, observation in series:
        if observation is not None:
            first_point = observation_px(observation, ctx.viewport_size)
            if first_point is not None:
                break
    if first_point is None:
        return PredicateResult(
            predicate="A2",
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
    lost = False
    notes: list[str] = []
    for _, observation in series:
        if observation is None or observation.state is HandleState.missing:
            lost = True
            continue
        point = observation_px(observation, ctx.viewport_size)
        if point is not None:
            displacement = max(displacement, float(np.linalg.norm(point - first_point)))
        if observation.state is HandleState.active:
            active = True

    responded = displacement > float(row.tau) or active or lost
    status = Status.FAIL if responded else Status.PASS
    if active:
        notes.append("active_state_observed")
    if displacement > float(row.tau):
        notes.append("displacement_observed")
    if lost:
        notes.append("handle_lost")
    return PredicateResult(
        predicate="A2",
        status=status,
        value=displacement,
        tau=row.tau,
        mdr=row.mdr,
        sigma=row.sigma_value,
        feasible=row.feasible,
        notes=notes,
    )
