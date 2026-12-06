"""Acceptance tests for A13 Settled."""

from tests.assertions.conftest import tolerance_rows
from vir.assertions.a13_settled import evaluate
from vir.contracts.results import Status
from vir.testing.faults import rebound_tail, spike_frame
from vir.testing.synthetic import TARGET_HANDLE_ID, make_drag_trace


def _row(spec, calib, ctx):
    return tolerance_rows(spec, calib, ctx)["A13"]


def test_settled_passes(spec, ctx, calib) -> None:
    """A stationary tail passes both criteria."""
    result = evaluate(make_drag_trace(), spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.PASS


def test_rebound_5px_s_fails_trend_only(spec, ctx, calib) -> None:
    """A 5 px/s rebound fails the trend criterion but not displacement."""
    trace = rebound_tail(make_drag_trace(), TARGET_HANDLE_ID, 5.0)
    result = evaluate(trace, spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.FAIL
    assert result.value["trend"] > 2.0
    assert result.value["disp"] < _row(spec, calib, ctx).tau["disp"]


def test_jump_10px_fails_disp(spec, ctx, calib) -> None:
    """A 10 px jump in the settle tail fails displacement."""
    trace = make_drag_trace()
    last_index = trace.frames[-1].index
    trace = spike_frame(trace, TARGET_HANDLE_ID, last_index, 10.0)
    result = evaluate(trace, spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.FAIL
    assert result.value["disp"] >= 8.0


def test_short_window_skipped(spec, ctx, calib) -> None:
    """A settle phase shorter than 0.5 s cannot be judged."""
    trace = make_drag_trace(settle_s=0.3)
    result = evaluate(trace, spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.SKIPPED
    assert result.reason == "short_window"
