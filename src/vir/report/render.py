"""Render human-readable and machine-readable case reports."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from vir.contracts.results import CaseResult, PredicateResult, Status


def _format_number(value: Any) -> str:
    if isinstance(value, dict):
        return "{" + ", ".join(f"{key}={_format_number(item)}" for key, item in value.items()) + "}"
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.4f}"
    return str(value)


def _predicate_line(result: PredicateResult) -> str:
    return (
        f"| {result.predicate} | {result.status.value} | {_format_number(result.value)} | "
        f"{_format_number(result.tau)} | {_format_number(result.mdr)} | "
        f"{str(result.feasible).lower()} | {result.reason or ''} |"
    )


def render_report(
    case_results: list[CaseResult],
    out_dir: Path,
    sigma_inputs: dict[str, float] | None = None,
    calibration_validity: str | None = None,
) -> None:
    """Write report.json and report.md into out_dir."""
    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    payload = {"cases": [case.model_dump(mode="json") for case in case_results]}
    (output / "report.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines: list[str] = ["# Visual Interaction Regression Report", ""]
    if sigma_inputs is not None:
        lines.append("## Sigma Inputs")
        lines.append("")
        lines.append("| name | value |")
        lines.append("|---|---|")
        for key, value in sigma_inputs.items():
            lines.append(f"| {key} | {_format_number(value)} |")
        lines.append("")
    if calibration_validity is not None:
        lines.append(f"**Calibration validity:** {calibration_validity}")
        lines.append("")

    for case in case_results:
        lines.append(f"## Case {case.case_id}: {case.verdict.value}")
        lines.append("")
        lines.append("| predicate | status | value | tau | MDR | feasible | reason |")
        lines.append("|---|---|---|---|---|---|---|")
        for result in case.predicates:
            lines.append(_predicate_line(result))
        lines.append("")

    lines.append("## Infeasible")
    lines.append("")
    infeasible = [
        f"- {case.case_id}/{result.predicate}"
        for case in case_results
        for result in case.predicates
        if not result.feasible
    ]
    lines.extend(infeasible or ["- none"])
    lines.append("")

    lines.append("## Skipped")
    lines.append("")
    skipped = [
        f"- {case.case_id}/{result.predicate}: {result.reason}"
        for case in case_results
        for result in case.predicates
        if result.status is Status.SKIPPED
    ]
    lines.extend(skipped or ["- none"])
    lines.append("")

    lines.append("## Degradations")
    lines.append("")
    degradations = [
        f"- {case.case_id}: `{record.code}` {record.detail}"
        for case in case_results
        for record in case.degradations
    ]
    lines.extend(degradations or ["- none"])
    lines.append("")

    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")
