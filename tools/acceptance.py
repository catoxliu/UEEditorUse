"""Total acceptance runner: boundary tests, unit tests and full selftest."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(command: list[str]) -> dict[str, object]:
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    return {
        "command": " ".join(command),
        "returncode": completed.returncode,
        "ok": completed.returncode == 0,
        "stdout_tail": completed.stdout[-2000:],
        "stderr_tail": completed.stderr[-2000:],
    }


def run_acceptance(seeds: int = 30, include_pytest: bool = True) -> dict[str, object]:
    """Run the acceptance gates and return a summary dict."""
    checks: list[dict[str, object]] = []
    if include_pytest:
        checks.append(_run([sys.executable, "-m", "pytest", "tests/test_boundary.py", "-q"]))
        checks.append(_run([sys.executable, "-m", "pytest", "-m", "not integration", "-q"]))
    from vir.testing.selftest import run_selftest

    report = run_selftest(seeds=seeds)
    checks.append(
        {
            "command": f"vir selftest --seeds {seeds}",
            "returncode": 0 if report.ok else 1,
            "ok": report.ok,
            "stdout_tail": json.dumps(
                [
                    {
                        "fault": row.fault,
                        "predicate": row.predicate,
                        "full": row.detect_rate_full,
                        "third": row.detect_rate_third,
                        "ok": row.ok,
                    }
                    for row in report.rows
                ]
            ),
            "stderr_tail": "",
        }
    )
    summary = {
        "ok": all(bool(check["ok"]) for check in checks),
        "seeds": seeds,
        "checks": checks,
        "selftest": report.model_dump(),
    }
    Path(ROOT / "acceptance_report.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    """CLI entry for tools/acceptance.py."""
    args = list(sys.argv[1:] if argv is None else argv)
    seeds = 30
    if "--seeds" in args:
        seeds = int(args[args.index("--seeds") + 1])
    summary = run_acceptance(seeds=seeds)
    print(json.dumps({"ok": summary["ok"], "checks": len(summary["checks"])}, indent=2))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
