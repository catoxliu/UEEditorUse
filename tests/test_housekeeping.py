"""Housekeeping guards: comment length and English-only project content."""

from __future__ import annotations

import io
import re
import tokenize
from pathlib import Path

HAN = re.compile(r"[\u4e00-\u9fff]")
PY_ROOTS = (Path("src"), Path("tests"), Path("tools"))
PRIMARY_DOCS = (
    Path("README.md"),
    Path("docs/OPERATIONS.md"),
    Path("docs/ADAPTER_GUIDE.md"),
    Path("projects/ue_wall_TEMPLATE/OPEN_QUESTIONS.md"),
)


def _python_files() -> list[Path]:
    return [
        path
        for root in PY_ROOTS
        for path in root.rglob("*.py")
        if "__pycache__" not in path.parts
    ]


def test_comments_fit_within_80_characters() -> None:
    """Any retained comment fits on one 80-character line."""
    violations: list[str] = []
    for path in _python_files():
        source = path.read_text(encoding="utf-8")
        tokens = tokenize.generate_tokens(io.StringIO(source).readline)
        for token in tokens:
            if token.type != tokenize.COMMENT:
                continue
            body = token.string.removeprefix("#").strip()
            if len(body) > 80:
                violations.append(f"{path}:{token.start[0]} ({len(body)} chars)")
    assert violations == []


def test_python_content_is_english() -> None:
    """Python sources contain no Han characters outside i18n references."""
    violations = [
        str(path)
        for path in _python_files()
        if HAN.search(path.read_text(encoding="utf-8"))
    ]
    assert violations == []


def test_primary_docs_are_english() -> None:
    """Primary docs are English; Chinese lives under docs/i18n/zh-CN."""
    violations = [
        str(path) for path in PRIMARY_DOCS if HAN.search(path.read_text(encoding="utf-8"))
    ]
    assert violations == []
