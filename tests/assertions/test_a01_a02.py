"""Acceptance tests for A1 and A2."""

from tests.assertions.conftest import force_state, pin_target, tolerance_rows
from vir.assertions import PredicateContext
from vir.assertions.a01_engaged import evaluate as evaluate_a1
from vir.assertions.a02_not_engaged import evaluate as evaluate_a2
from vir.contracts.observation import HandleState
from vir.contracts.results import Status
from vir.testing.faults import shift_handle, spike_frame
from vir.testing.synthetic import TARGET_HANDLE_ID, make_drag_trace


def _rows(spec, calib, ctx):
    rows = tolerance_rows(spec, calib, ctx)
    return rows["A1"], rows["A2"]


def test_a1_perfect_trace_passes(spec, ctx, calib) -> None:
    """An engaged synthetic drag passes A1."""
    row_a1, _ = _rows(spec, calib, ctx)
    result = evaluate_a1(make_drag_trace(), spec, row_a1, calib, ctx)
    assert result.status is Status.PASS
    assert result.value > row_a1.tau


def test_a1_displacement_without_state_fails(spec, ctx, calib) -> None:
    """Movement alone is not engagement."""
    row_a1, _ = _rows(spec, calib, ctx)
    trace = force_state(make_drag_trace(), HandleState.hover)
    result = evaluate_a1(trace, spec, row_a1, calib, ctx)
    assert result.status is Status.FAIL
    assert "no_active_state" in result.notes


def test_a1_shift5_still_passes(spec, ctx, calib) -> None:
    """A 5 px offset does not break engagement detection."""
    row_a1, _ = _rows(spec, calib, ctx)
    trace = shift_handle(make_drag_trace(), TARGET_HANDLE_ID, 5.0)
    assert evaluate_a1(trace, spec, row_a1, calib, ctx).status is Status.PASS


def test_a1_missing_active_baseline_skipped(spec, ctx, calib) -> None:
    """Absent active-state baseline keys degrade A1 explicitly."""
    row_a1, _ = _rows(spec, calib, ctx)
    restricted = PredicateContext(
        viewport_size=ctx.viewport_size,
        sigma_inputs=ctx.sigma_inputs,
        baseline_crops={"default": object()},
    )
    result = evaluate_a1(make_drag_trace(), spec, row_a1, calib, restricted)
    assert result.status is Status.SKIPPED
    assert result.reason == "missing_active_baseline"


def test_a2_no_response_passes(spec, ctx, calib) -> None:
    """A pinned handle that stays hover passes the negative case."""
    _, row_a2 = _rows(spec, calib, ctx)
    trace = pin_target(make_drag_trace(), HandleState.hover)
    result = evaluate_a2(trace, spec, row_a2, calib, ctx)
    assert result.status is Status.PASS
    assert result.value <= row_a2.tau


def test_a2_response_fails(spec, ctx, calib) -> None:
    """A normal engaged drag fails the negative case."""
    _, row_a2 = _rows(spec, calib, ctx)
    result = evaluate_a2(make_drag_trace(), spec, row_a2, calib, ctx)
    assert result.status is Status.FAIL


def test_a2_pinned_but_spiked_fails(spec, ctx, calib) -> None:
    """Any response motion during the window fails the negative case."""
    _, row_a2 = _rows(spec, calib, ctx)
    trace = spike_frame(pin_target(make_drag_trace()), TARGET_HANDLE_ID, 30, 5.0)
    assert evaluate_a2(trace, spec, row_a2, calib, ctx).status is Status.FAIL


def test_a2_active_state_fails(spec, ctx, calib) -> None:
    """An active state alone is a response even without displacement."""
    _, row_a2 = _rows(spec, calib, ctx)
    trace = pin_target(make_drag_trace(), HandleState.active)
    result = evaluate_a2(trace, spec, row_a2, calib, ctx)
    assert result.status is Status.FAIL
    assert "active_state_observed" in result.notes
