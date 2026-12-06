"""M0 16-item self-check executor: data table plus manual questions."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

OPEN_QUESTIONS = [
    "Q1: handle physical form and world size? (blocks A11)",
    "Q2: is SendInput filtered by the project input layer? (blocks A1/A3-A10/A13)",
    "Q3: basis and tolerance for size limits? (blocks A9)",
    "Q4: delta_spec value and business meaning? (blocks feasibility)",
    "Q5: snap rule and step size? (blocks A10)",
]

M0_ITEMS: list[dict[str, Any]] = [
    {"id": 1, "name": "capture_chain", "kind": "technical", "degradation": "capture_fps_too_low"},
    {"id": 2, "name": "color_space", "kind": "technical", "degradation": "color_mismatch"},
    {"id": 3, "name": "dpi_client_rect", "kind": "technical", "degradation": "dpi_mismatch"},
    {"id": 4, "name": "camera_stillness", "kind": "technical", "degradation": "camera_moved"},
    {"id": 5, "name": "noise_floor", "kind": "technical", "degradation": "render_nondeterministic"},
    {
        "id": 6,
        "name": "screen_percentage",
        "kind": "technical",
        "degradation": "render_nondeterministic",
    },
    {"id": 7, "name": "slate_event_merge", "kind": "technical", "degradation": "no_input_path"},
    {
        "id": 8,
        "name": "slate_composition",
        "kind": "technical",
        "degradation": "render_nondeterministic",
    },
    {"id": 9, "name": "hdr_linear", "kind": "technical", "degradation": "color_mismatch"},
    {"id": 10, "name": "focus_modal", "kind": "technical", "degradation": "no_input_path"},
    {
        "id": 11,
        "name": "borderless_client_rect",
        "kind": "technical",
        "degradation": "dpi_mismatch",
    },
    {
        "id": 12,
        "name": "s1_render",
        "kind": "technical",
        "degradation": "render_nondeterministic",
    },
    {"id": 13, "name": "s2_input", "kind": "technical", "degradation": "no_input_path"},
    {"id": 14, "name": "s3_world", "kind": "technical", "degradation": "geometry_unavailable"},
    {"id": 15, "name": "s4_spec", "kind": "manual", "degradation": "spec_unconfirmed"},
    {"id": 16, "name": "s5_appearance", "kind": "technical", "degradation": "no_appearance_keys"},
]


class M0ItemResult(BaseModel):
    """One M0 checklist item result."""

    id: int
    name: str
    status: Literal["pass", "fail", "manual", "skip"]
    evidence: str = ""
    degradation: str | None = None
    questions: list[str] = Field(default_factory=list)


class M0Report(BaseModel):
    """Complete M0 report."""

    items: list[M0ItemResult]
    questions: list[str]
    ok: bool


def run_m0(
    products: dict[int, Any] | None = None,
    questions: list[str] | None = None,
) -> M0Report:
    """Execute the 16-item checklist using supplied technical products."""
    products = products or {}
    questions = questions or list(OPEN_QUESTIONS)
    results: list[M0ItemResult] = []
    for item in M0_ITEMS:
        if item["kind"] == "manual":
            results.append(
                M0ItemResult(
                    id=item["id"],
                    name=item["name"],
                    status="manual",
                    evidence="requires product owner answer",
                    degradation=item["degradation"],
                    questions=questions,
                )
            )
            continue
        if item["id"] not in products:
            results.append(
                M0ItemResult(
                    id=item["id"],
                    name=item["name"],
                    status="skip",
                    evidence="product not provided",
                    degradation=item["degradation"],
                )
            )
            continue
        product = products[item["id"]]
        passed = bool(product.get("passed", False)) if isinstance(product, dict) else bool(product)
        evidence = str(product.get("evidence", "")) if isinstance(product, dict) else str(product)
        results.append(
            M0ItemResult(
                id=item["id"],
                name=item["name"],
                status="pass" if passed else "fail",
                evidence=evidence,
                degradation=None if passed else item["degradation"],
            )
        )
    return M0Report(
        items=results,
        questions=questions,
        ok=not any(item.status == "fail" for item in results),
    )


def write_m0_report(report: M0Report, path: Path) -> None:
    """Write the M0 report JSON."""
    Path(path).write_text(report.model_dump_json(indent=2), encoding="utf-8")
