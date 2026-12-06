"""A7: dragging one handle must not move unrelated handles."""

from __future__ import annotations

import numpy as np

from vir.assertions import PredicateContext, observation_px, phase_frames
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
    """Compare every other handle's drag displacement with its hover baseline."""
    del calib
    hover = phase_frames(trace, "hover")
    drag = phase_frames(trace, "drag")
    handle_ids = sorted(
        {
            observation.id
            for frame in drag
            for observation in frame.observations
            if observation.id != spec.handle_id
        }
    )
    if not handle_ids:
        return PredicateResult(
            predicate="A7",
            status=Status.SKIPPED,
            value=0.0,
            tau=row.tau,
            mdr=row.mdr,
            sigma=row.sigma_value,
            feasible=row.feasible,
            reason="no_other_handles",
        )

    overall = 0.0
    notes: list[str] = []
    for handle_id in handle_ids:
        baseline = None
        for frame in reversed(hover):
            if frame.t >= trace.phases.press_t:
                continue
            match = next(
                (observation for observation in frame.observations if observation.id == handle_id),
                None,
            )
            if match is not None and match.state is not HandleState.missing:
                baseline = observation_px(match, ctx.viewport_size)
                if baseline is not None:
                    break
        if baseline is None:
            notes.append(f"{handle_id}:missing_baseline")
            continue
        maximum = 0.0
        for frame in drag:
            match = next(
                (observation for observation in frame.observations if observation.id == handle_id),
                None,
            )
            if match is None or match.state is HandleState.missing:
                continue
            point = observation_px(match, ctx.viewport_size)
            if point is not None:
                maximum = max(maximum, float(np.linalg.norm(point - baseline)))
        overall = max(overall, maximum)
        notes.append(f"{handle_id}:{maximum:.3f}px")

    status = Status.FAIL if overall >= float(row.tau) else Status.PASS
    return PredicateResult(
        predicate="A7",
        status=status,
        value=overall,
        tau=row.tau,
        mdr=row.mdr,
        sigma=row.sigma_value,
        feasible=row.feasible,
        notes=notes,
    )
