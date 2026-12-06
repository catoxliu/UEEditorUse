"""Acceptance tests for A3 TracksCursor."""

import pytest

from tests.assertions.conftest import tolerance_rows
from vir.assertions.a03_tracks_cursor import evaluate
from vir.contracts.results import Status
from vir.testing.faults import delay_handle, shift_handle, spike_frame
from vir.testing.synthetic import TARGET_HANDLE_ID, make_drag_trace


def _row(spec, calib, ctx):
    return tolerance_rows(spec, calib, ctx)["A3"]


def test_lag_absorbed(spec, ctx, calib) -> None:
    """The factory's 33 ms lag is estimated and absorbed."""
    result = evaluate(make_drag_trace(lag_s=0.033), spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.PASS
    assert result.value["delta_ms"] == pytest.approx(33.0, abs=5.0)


def test_shift5_fails_shift2_passes(spec, ctx, calib) -> None:
    """A 5 px offset fails; a 2 px offset does not."""
    row = _row(spec, calib, ctx)
    shifted5 = shift_handle(make_drag_trace(), TARGET_HANDLE_ID, 5.0)
    shifted2 = shift_handle(make_drag_trace(), TARGET_HANDLE_ID, 2.0)
    result5 = evaluate(shifted5, spec, row, calib, ctx)
    result2 = evaluate(shifted2, spec, row, calib, ctx)
    assert result5.status is Status.FAIL
    assert result2.status is not Status.FAIL


def test_spike15_fails_max_not_p50(spec, ctx, calib) -> None:
    """A single 15 px spike is visible in max but not in p50."""
    row = _row(spec, calib, ctx)
    trace = spike_frame(make_drag_trace(), TARGET_HANDLE_ID, 30, 15.0)
    result = evaluate(trace, spec, row, calib, ctx)
    assert result.status is Status.FAIL
    assert result.value["p50"] < row.tau["p50"]
    assert result.value["max"] >= row.tau["max"]


def test_delay80_fails(spec, ctx, calib) -> None:
    """An additional 80 ms response delay is a regression."""
    row = _row(spec, calib, ctx)
    trace = delay_handle(make_drag_trace(), TARGET_HANDLE_ID, 0.080)
    result = evaluate(trace, spec, row, calib, ctx)
    assert result.status is Status.FAIL


def test_missing_frame_fails_with_reason(spec, ctx, calib) -> None:
    """Any missing drag observation fails A3 explicitly."""
    row = _row(spec, calib, ctx)
    trace = make_drag_trace().model_copy(deep=True)
    target = trace.observations[30].observations[0]
    target.state = target.state.missing
    target.uv = None
    target.bbox = None
    target.appearance = None
    result = evaluate(trace, spec, row, calib, ctx)
    assert result.status is Status.FAIL
    assert result.reason == "handle_lost"


def test_clock_domain_skipped(spec, ctx, calib) -> None:
    """Non-OS clock domains are refused rather than guessed."""
    row = _row(spec, calib, ctx)
    trace = make_drag_trace().model_copy(deep=True)
    trace.meta.intent_clock_domain = "engine_tick"
    result = evaluate(trace, spec, row, calib, ctx)
    assert result.status is Status.SKIPPED
    assert result.reason == "clock_domain_mismatch"
