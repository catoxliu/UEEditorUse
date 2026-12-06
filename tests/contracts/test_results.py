"""Acceptance tests for result contracts."""

import pytest
from pydantic import ValidationError

from vir.contracts.results import (
    CaseResult,
    CaseVerdict,
    DegradationRecord,
    PredicateResult,
    Status,
)


def test_predicate_result_roundtrip() -> None:
    """PredicateResult survives a JSON roundtrip."""
    result = PredicateResult(
        predicate="A1",
        status=Status.PASS,
        value=4.0,
        tau=4.5,
        mdr=2.0,
        sigma=0.7,
        feasible=True,
        notes=["ok"],
    )
    assert PredicateResult.model_validate_json(result.model_dump_json()) == result


def test_skipped_requires_reason() -> None:
    """SKIPPED without a reason violates the contract."""
    with pytest.raises(ValidationError):
        PredicateResult(
            predicate="A3",
            status=Status.SKIPPED,
            value=0.0,
            tau=1.0,
            mdr=None,
            sigma=None,
            feasible=False,
        )


def test_case_verdict_enum() -> None:
    """Case verdicts are frozen to four values."""
    assert {v.value for v in CaseVerdict} == {"pass", "watch", "fail", "infeasible"}
    with pytest.raises(ValidationError):
        CaseResult(
            case_id="c",
            verdict="unknown",
            predicates=[],
            degradations=[],
            delta_ms=None,
            artifacts_dir=None,
        )


def test_case_result_roundtrip() -> None:
    """CaseResult survives a JSON roundtrip including degradations."""
    result = CaseResult(
        case_id="P0",
        verdict=CaseVerdict.WATCH,
        predicates=[],
        degradations=[DegradationRecord(code="no_l6", detail="optional level")],
        delta_ms=33.0,
        artifacts_dir=None,
    )
    assert CaseResult.model_validate_json(result.model_dump_json()) == result
