"""Three-tier judgement and case verdict aggregation (SPEC §6.5, §4.5)."""

from __future__ import annotations

from collections.abc import Mapping

from vir.contracts.results import CaseVerdict, PredicateResult, Status

_RANK = {Status.PASS: 0, Status.WATCH: 1, Status.FAIL: 2}


def tier(value: float, tau: float) -> Status:
    """Classify a value against one threshold: PASS < tau, WATCH < 1.5*tau, else FAIL."""
    if value < tau:
        return Status.PASS
    if value < 1.5 * tau:
        return Status.WATCH
    return Status.FAIL


def tier_multi(
    dict_values: Mapping[str, float], dict_taus: Mapping[str, float]
) -> Status:
    """Return the worst tier across multiple criteria."""
    if not dict_values:
        return Status.PASS
    statuses = [tier(float(value), float(dict_taus[key])) for key, value in dict_values.items()]
    return max(statuses, key=lambda status: _RANK[status])


def aggregate(results: list[PredicateResult]) -> CaseVerdict:
    """Aggregate predicate results into one case verdict per the frozen rules."""
    if any(result.status is Status.FAIL for result in results):
        return CaseVerdict.FAIL
    if any(
        not result.feasible and result.status in (Status.PASS, Status.WATCH)
        for result in results
    ):
        return CaseVerdict.INFEASIBLE
    if any(result.status is Status.WATCH for result in results):
        return CaseVerdict.WATCH
    return CaseVerdict.PASS
