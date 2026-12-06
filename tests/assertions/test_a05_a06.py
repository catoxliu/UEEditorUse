"""Acceptance tests for A5 continuity and A6 monotonicity."""

from tests.assertions.conftest import tolerance_rows
from vir.assertions.a05_continuity import evaluate as evaluate_a5
from vir.assertions.a06_monotone import evaluate as evaluate_a6
from vir.contracts.results import Status
from vir.testing.faults import spike_frame
from vir.testing.synthetic import TARGET_HANDLE_ID, make_drag_trace


def _rows(spec, calib, ctx):
    rows = tolerance_rows(spec, calib, ctx)
    return rows["A5"], rows["A6"]


def test_fast_drag_no_false_positive(spec, ctx, calib) -> None:
    """A 2000 px/s perfect drag does not look like a discontinuity."""
    row5, _ = _rows(spec, calib, ctx)
    trace = make_drag_trace(speed_px_s=2000.0)
    assert evaluate_a5(trace, spec, row5, calib, ctx).status is Status.PASS


def test_spike15_fails_a5(spec, ctx, calib) -> None:
    """A 15 px single-frame spike violates continuity."""
    row5, _ = _rows(spec, calib, ctx)
    trace = spike_frame(make_drag_trace(), TARGET_HANDLE_ID, 30, 15.0)
    result = evaluate_a5(trace, spec, row5, calib, ctx)
    assert result.status is Status.FAIL
    assert result.value >= row5.tau


def test_small_spike_passes_a5(spec, ctx, calib) -> None:
    """A 2 px spike stays within tolerance."""
    row5, _ = _rows(spec, calib, ctx)
    trace = spike_frame(make_drag_trace(), TARGET_HANDLE_ID, 30, 2.0)
    assert evaluate_a5(trace, spec, row5, calib, ctx).status is not Status.FAIL


def test_backstep_10px_fails_a6(spec, ctx, calib) -> None:
    """A 10 px backward step exceeds the one-sided monotonicity tolerance."""
    _, row6 = _rows(spec, calib, ctx)
    trace = spike_frame(make_drag_trace(), TARGET_HANDLE_ID, 30, -10.0)
    result = evaluate_a6(trace, spec, row6, calib, ctx)
    assert result.status is Status.FAIL
    assert result.value > row6.tau


def test_backstep_2px_passes_a6(spec, ctx, calib) -> None:
    """A 2 px backward step is tolerated."""
    _, row6 = _rows(spec, calib, ctx)
    trace = spike_frame(make_drag_trace(), TARGET_HANDLE_ID, 30, -2.0)
    assert evaluate_a6(trace, spec, row6, calib, ctx).status is Status.PASS


def test_perfect_trace_passes_a6(spec, ctx, calib) -> None:
    """A perfect monotone drag passes A6."""
    _, row6 = _rows(spec, calib, ctx)
    assert evaluate_a6(make_drag_trace(), spec, row6, calib, ctx).status is Status.PASS
