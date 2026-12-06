"""Result contracts: predicate results, case verdicts and degradation records."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class DegradationRecord(BaseModel):
    """An explicit, reportable capability degradation."""

    code: str
    detail: str


class Status(StrEnum):
    """Three-tier predicate status plus explicit skipped."""

    PASS = "pass"
    WATCH = "watch"
    FAIL = "fail"
    SKIPPED = "skipped"


class PredicateResult(BaseModel):
    """Outcome of one predicate over one trace."""

    predicate: str
    status: Status
    value: float | dict[str, float]
    tau: float | dict[str, float]
    mdr: float | dict[str, float] | None
    sigma: float | None
    feasible: bool
    reason: str | None = None
    notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _require_skip_reason(self) -> PredicateResult:
        """A SKIPPED result must state why it was skipped."""
        if self.status is Status.SKIPPED and not self.reason:
            raise ValueError("status=skipped requires a non-empty reason")
        return self


class CaseVerdict(StrEnum):
    """Aggregated verdict for one case."""

    PASS = "pass"
    WATCH = "watch"
    FAIL = "fail"
    INFEASIBLE = "infeasible"


class CaseResult(BaseModel):
    """Evaluation result for one case, including explicit degradations."""

    case_id: str
    verdict: CaseVerdict
    predicates: list[PredicateResult]
    degradations: list[DegradationRecord]
    delta_ms: float | None
    artifacts_dir: str | None
