"""Acceptance tests for the M0 checklist executor."""

import json

from vir_adapter_ue.m0 import M0_ITEMS, run_m0, write_m0_report


def test_all_16_items_present() -> None:
    """The checklist contains all 16 items."""
    assert len(M0_ITEMS) == 16
    report = run_m0()
    assert len(report.items) == 16
    assert {item.id for item in report.items} == set(range(1, 17))


def test_manual_items_listed_with_questions() -> None:
    """Manual items expose the open questions."""
    report = run_m0()
    manual = [item for item in report.items if item.status == "manual"]
    assert manual
    assert manual[0].questions
    assert report.questions


def test_failure_maps_to_degradation_code() -> None:
    """A failed technical check carries its degradation code."""
    report = run_m0(products={1: {"passed": False, "evidence": "40 fps"}})
    item = next(item for item in report.items if item.id == 1)
    assert item.status == "fail"
    assert item.degradation == "capture_fps_too_low"
    assert not report.ok


def test_report_json_schema(tmp_path) -> None:
    """The report writes valid JSON with items/questions/ok."""
    report = run_m0(products={1: True})
    path = tmp_path / "m0_report.json"
    write_m0_report(report, path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert set(payload) == {"items", "questions", "ok"}
    assert payload["items"][0]["status"] == "pass"
