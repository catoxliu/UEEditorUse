"""Static boundary discipline checks (SPEC §8.1).

The scanners are plain functions so the rules themselves can be verified with
temporary fixture trees.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

KERNEL_PROHIBITED_IMPORTS = {
    "vir_platform_win",
    "vir_adapter_ue",
    "dxcam",
    "pygame",
    "ctypes",
    "winreg",
    "msvcrt",
}
KERNEL_PROHIBITED_WORDS = ("unreal", "ue5", "slate", "umg", "lumen")
ASSERTIONS_PROHIBITED_IMPORTS = {"vir.ports", "vir.perception", "vir.orchestrator"}
ADAPTER_PROHIBITED_IMPORTS = {"vir.assertions", "vir.tolerance"}


def python_files(root: Path) -> list[Path]:
    """Return all Python files below ``root`` sorted by path."""
    if not root.exists():
        return []
    return sorted(root.rglob("*.py"))


def _matches(module: str, forbidden: set[str]) -> bool:
    return any(module == name or module.startswith(name + ".") for name in forbidden)


def scan_imports(root: Path, forbidden: set[str]) -> list[str]:
    """Return human-readable violations of forbidden imports under ``root``."""
    violations: list[str] = []
    for path in python_files(root):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            modules: list[str] = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                modules = [node.module]
            for module in modules:
                if _matches(module, forbidden):
                    violations.append(f"{path}:{node.lineno}: forbidden import {module}")
    return violations


def scan_words(root: Path, words: tuple[str, ...] = KERNEL_PROHIBITED_WORDS) -> list[str]:
    """Return source locations containing engine-specific words (case-insensitive)."""
    if not words:
        return []
    pattern = re.compile(r"\b(" + "|".join(re.escape(word) for word in words) + r")\b", re.I)
    violations: list[str] = []
    for path in python_files(root):
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            for match in pattern.finditer(line):
                violations.append(f"{path}:{lineno}: forbidden word {match.group(0)}")
    return violations


def test_kernel_import_boundary() -> None:
    """The kernel must not import platform, engine or OS modules."""
    assert scan_imports(SRC / "vir", KERNEL_PROHIBITED_IMPORTS) == []


def test_kernel_has_no_engine_words() -> None:
    """Kernel source and comments must not mention engine-specific names."""
    assert scan_words(SRC / "vir") == []


def test_assertions_import_boundary() -> None:
    """Assertions may depend only on contracts, never on ports/perception/orchestrator."""
    assert scan_imports(SRC / "vir" / "assertions", ASSERTIONS_PROHIBITED_IMPORTS) == []


def test_adapter_import_boundary() -> None:
    """Boundary packages must not import assertion or tolerance internals."""
    violations = scan_imports(SRC / "vir_platform_win", ADAPTER_PROHIBITED_IMPORTS)
    violations += scan_imports(SRC / "vir_adapter_ue", ADAPTER_PROHIBITED_IMPORTS)
    assert violations == []


def test_import_scanner_detects_violations(tmp_path: Path) -> None:
    """The import scanner catches direct, dotted and from-imports."""
    package = tmp_path / "vir"
    package.mkdir()
    (package / "bad.py").write_text(
        "import ctypes\nfrom dxcam import create\nimport vir_platform_win.dpi\n",
        encoding="utf-8",
    )
    violations = scan_imports(package, KERNEL_PROHIBITED_IMPORTS)
    assert len(violations) == 3
    assert all("bad.py" in violation for violation in violations)


def test_word_scanner_detects_violations(tmp_path: Path) -> None:
    """The word scanner is case-insensitive and reports line numbers."""
    package = tmp_path / "vir"
    package.mkdir()
    (package / "bad.py").write_text("# references UNREAL and Slate\n", encoding="utf-8")
    violations = scan_words(package)
    assert len(violations) == 2
    assert violations[0].endswith("forbidden word UNREAL")


def test_assertion_and_adapter_rules_detect_violations(tmp_path: Path) -> None:
    """The narrower dependency rules catch reverse imports."""
    assertions = tmp_path / "assertions"
    assertions.mkdir()
    (assertions / "leak.py").write_text("from vir.perception import pipeline\n", encoding="utf-8")
    assert scan_imports(assertions, ASSERTIONS_PROHIBITED_IMPORTS)

    adapter = tmp_path / "adapter"
    adapter.mkdir()
    (adapter / "leak.py").write_text("import vir.tolerance.derive\n", encoding="utf-8")
    assert scan_imports(adapter, ADAPTER_PROHIBITED_IMPORTS)
