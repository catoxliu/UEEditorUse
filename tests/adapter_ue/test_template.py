"""Acceptance checks for the UE project template and open questions."""

from pathlib import Path

import pytest

from vir.errors import ContractError
from vir.project.loader import load_project

ROOT = Path("projects/ue_wall_TEMPLATE")


def test_unfilled_template_rejected_by_loader() -> None:
    """The loader refuses a template with __FILL_ME__ values."""
    with pytest.raises(ContractError, match="unfilled template"):
        load_project(ROOT)


def test_open_questions_cover_8_items() -> None:
    """The open-question document covers all eight SPEC items and the five adapter questions."""
    text = (ROOT / "OPEN_QUESTIONS.md").read_text(encoding="utf-8")
    for index in range(1, 14):
        assert f"{index}." in text
    assert "Blocks A8" in text
    assert "Blocks A9" in text
