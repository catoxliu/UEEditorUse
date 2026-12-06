"""Acceptance tests for A7 Isolated."""

from tests.assertions.conftest import tolerance_rows
from vir.assertions.a07_isolated import evaluate
from vir.contracts.results import Status
from vir.testing.faults import move_other
from vir.testing.synthetic import make_drag_trace


def _row(spec, calib, ctx):
    return tolerance_rows(spec, calib, ctx)["A7"]


def test_move_other_8px_fails(spec, ctx, calib) -> None:
    """Moving another handle by 8 px violates isolation."""
    trace = move_other(make_drag_trace(), "other_0", 8.0)
    result = evaluate(trace, spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.FAIL
    assert result.value >= 8.0


def test_move_other_2px_passes(spec, ctx, calib) -> None:
    """A 2 px disturbance is within the Bonferroni threshold."""
    trace = move_other(make_drag_trace(), "other_0", 2.0)
    assert evaluate(trace, spec, _row(spec, calib, ctx), calib, ctx).status is Status.PASS


def test_no_others_skipped(spec, ctx, calib) -> None:
    """A case with no other handles is explicitly skipped."""
    trace = make_drag_trace(n_other_handles=0)
    result = evaluate(trace, spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.SKIPPED
    assert result.reason == "no_other_handles"


def test_perfect_trace_passes(spec, ctx, calib) -> None:
    """Static other handles pass within measurement noise."""
    result = evaluate(make_drag_trace(), spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.PASS
