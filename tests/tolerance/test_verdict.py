"""Acceptance tests for tiering and verdict aggregation."""

import pytest
from pydantic import ValidationError

from vir.contracts.results import CaseVerdict, PredicateResult, Status
from vir.tolerance.verdict import aggregate, tier, tier_multi


def _result(status: Status, feasible: bool = True, reason: str | None = None) -> PredicateResult:
    return PredicateResult(
        predicate="A1",
        status=status,
        value=0.0,
        tau=1.0,
        mdr=1.0,
        sigma=0.1,
        feasible=feasible,
        reason=reason,
    )


def test_tier_boundaries() -> None:
    """Tier boundaries are PASS < tau <= WATCH < 1.5*tau <= FAIL."""
    tau = 4.0
    epsilon = 1e-9
    assert tier(tau - epsilon, tau) is Status.PASS
    assert tier(tau, tau) is Status.WATCH
    assert tier(1.5 * tau - epsilon, tau) is Status.WATCH
    assert tier(1.5 * tau, tau) is Status.FAIL


def test_tier_multi_returns_worst() -> None:
    """The worst criterion determines a multi-criterion predicate."""
    values = {"p50": 1.0, "p95": 3.0, "max": 9.0}
    taus = {"p50": 2.0, "p95": 3.0, "max": 6.0}
    assert tier_multi(values, taus) is Status.FAIL


def test_aggregate_fail_dominates() -> None:
    """Any FAIL produces a FAIL verdict."""
    assert aggregate([_result(Status.PASS), _result(Status.FAIL)]) is CaseVerdict.FAIL


def test_infeasible_pass_becomes_infeasible() -> None:
    """An infeasible PASS/WATCH becomes INFEASIBLE, never a silent pass."""
    assert aggregate([_result(Status.PASS, feasible=False)]) is CaseVerdict.INFEASIBLE
    assert aggregate([_result(Status.WATCH, feasible=False)]) is CaseVerdict.INFEASIBLE


def test_fail_beats_infeasible() -> None:
    """FAIL dominates INFEASIBLE."""
    results = [_result(Status.FAIL), _result(Status.PASS, feasible=False)]
    assert aggregate(results) is CaseVerdict.FAIL


def test_skipped_does_not_change_verdict() -> None:
    """SKIPPED alone leaves the verdict at PASS."""
    results = [_result(Status.PASS), _result(Status.SKIPPED, reason="extrapolated")]
    assert aggregate(results) is CaseVerdict.PASS


def test_watch_aggregation() -> None:
    """WATCH propagates when nothing worse exists."""
    assert aggregate([_result(Status.PASS), _result(Status.WATCH)]) is CaseVerdict.WATCH


def test_skipped_requires_reason_at_construction() -> None:
    """The contract refuses a SKIPPED result without a reason."""
    with pytest.raises(ValidationError):
        _result(Status.SKIPPED)
