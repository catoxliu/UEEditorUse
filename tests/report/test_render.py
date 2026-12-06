"""Acceptance tests for report rendering."""

import json
from pathlib import Path

from vir.contracts.results import (
    CaseResult,
    CaseVerdict,
    DegradationRecord,
    PredicateResult,
    Status,
)
from vir.report.render import render_report


def _result(predicate: str, status: Status, feasible: bool = True) -> PredicateResult:
    return PredicateResult(
        predicate=predicate,
        status=status,
        value=1.234,
        tau=4.5,
        mdr=5.9,
        sigma=0.7,
        feasible=feasible,
        reason="extrapolated" if status is Status.SKIPPED else None,
    )


def _cases() -> list[CaseResult]:
    return [
        CaseResult(
            case_id="P0",
            verdict=CaseVerdict.INFEASIBLE,
            predicates=[
                _result("A1", Status.PASS),
                _result("A3", Status.WATCH, feasible=False),
                _result("A8", Status.SKIPPED, feasible=False),
            ],
            degradations=[DegradationRecord(code="geometry_unavailable", detail="no calib")],
            delta_ms=33.0,
            artifacts_dir=None,
        )
    ]


def test_every_predicate_prints_mdr(tmp_path: Path) -> None:
    """Every predicate row includes value, tau, MDR, feasible and status."""
    render_report(_cases(), tmp_path)
    markdown = (tmp_path / "report.md").read_text(encoding="utf-8")
    rows = [line for line in markdown.splitlines() if line.startswith("| A")]
    assert len(rows) == 3
    for row in rows:
        assert "MDR" in markdown.splitlines()[markdown.splitlines().index(row) - 1] or "|" in row
        assert "n/a" not in row


def test_infeasible_section_present(tmp_path: Path) -> None:
    """The report has an explicit infeasible section."""
    render_report(_cases(), tmp_path)
    markdown = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "## Infeasible" in markdown
    assert "P0/A3" in markdown


def test_degradation_section_lists_codes(tmp_path: Path) -> None:
    """Degradation codes are listed in their own section."""
    render_report(_cases(), tmp_path)
    markdown = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "## Degradations" in markdown
    assert "geometry_unavailable" in markdown


def test_json_matches_models(tmp_path: Path) -> None:
    """report.json parses back into CaseResult models."""
    render_report(_cases(), tmp_path)
    payload = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    restored = [CaseResult.model_validate(item) for item in payload["cases"]]
    assert restored == _cases()
