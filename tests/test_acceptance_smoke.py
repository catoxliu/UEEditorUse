"""Smoke test for the total-acceptance report shape."""

import json
from pathlib import Path

from tools.acceptance import run_acceptance


def test_acceptance_report_schema() -> None:
    """The acceptance runner emits a JSON summary with all gates."""
    summary = run_acceptance(seeds=2, include_pytest=False)
    assert set(summary) == {"ok", "seeds", "checks", "selftest"}
    assert summary["selftest"]["rows"]
    assert all("ok" in check for check in summary["checks"])
    report_path = Path("acceptance_report.json")
    payload = json.loads(report_path.read_text(encoding="utf-8"))
    assert payload["seeds"] == 2
    report_path.unlink()
