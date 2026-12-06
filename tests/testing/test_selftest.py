"""Acceptance tests for the self-test framework itself."""

import json

from vir.testing.selftest import SelftestReport, run_selftest

SUBSET = [
    "shift_handle_5px",
    "scale_response_0.95",
    "spike_frame_15px",
    "move_other_8px",
    "rebound_tail_5px_s",
]


def test_selftest_subset_all_ok() -> None:
    """The core fault/predicate pairs meet the 90%/10% criteria."""
    report = run_selftest(seeds=10, faults=SUBSET)
    assert report.ok
    assert all(row.ok for row in report.rows)


def test_report_json_schema() -> None:
    """The report serializes and parses with the documented fields."""
    report = run_selftest(seeds=3, faults=["shift_handle_5px"])
    payload = json.loads(report.model_dump_json())
    assert payload["seeds"] == 3
    row = payload["rows"][0]
    assert set(row) == {
        "fault",
        "predicate",
        "delta",
        "detect_rate_full",
        "detect_rate_third",
        "ok",
    }
    assert SelftestReport.model_validate(payload) == report


def test_third_delta_not_oversensitive() -> None:
    """Delta/3 injections stay below the 10% false-positive budget."""
    report = run_selftest(seeds=10, faults=SUBSET)
    assert all(row.detect_rate_third <= 0.10 for row in report.rows)
