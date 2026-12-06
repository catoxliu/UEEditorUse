"""Acceptance tests for A10 MetricDelta."""

import pytest

from tests.assertions.conftest import tolerance_rows
from vir.assertions.a10_metric_delta import evaluate
from vir.contracts.results import Status
from vir.testing.faults import scale_response
from vir.testing.synthetic import TARGET_HANDLE_ID, make_calibration, make_drag_trace


def _row(spec, calib, ctx):
    return tolerance_rows(spec, calib, ctx)["A10"]


def test_spec_delta_passes(spec, ctx, calib) -> None:
    """A 400 px drag at 100 px/m matches delta_spec_m = 4.0 m."""
    result = evaluate(make_drag_trace(), spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.PASS
    assert result.value == pytest.approx(4.0, abs=0.05)


def test_wrong_delta_05m_fails(spec, ctx, calib) -> None:
    """A 0.5 m metric error is a regression."""
    trace = scale_response(make_drag_trace(), TARGET_HANDLE_ID, 0.875, phase="all")
    result = evaluate(trace, spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.FAIL
    assert result.value == pytest.approx(3.5, abs=0.1)


def test_far_end_tolerance_wider(spec, ctx) -> None:
    """The world tolerance grows as the local scale falls."""
    near_calib = make_calibration((1280, 720), 100.0, perspective=False).faces[0]
    far_calib = make_calibration((1280, 720), 10.0, perspective=False).faces[0]
    near = tolerance_rows(spec, near_calib, ctx)["A10"].tau
    far = tolerance_rows(spec, far_calib, ctx)["A10"].tau
    assert far > 5.0 * near


def test_snap_active_skipped(spec, ctx, calib) -> None:
    """Snapping without correction support cannot be judged."""
    snapped = spec.model_copy(update={"snap_step_m": 0.1})
    result = evaluate(make_drag_trace(), snapped, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.SKIPPED
    assert result.reason == "snap_active"


def test_no_delta_spec_skipped(spec, ctx, calib) -> None:
    """Missing delta_spec_m skips A10."""
    no_spec = spec.model_copy(update={"delta_spec_m": None})
    result = evaluate(make_drag_trace(), no_spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.SKIPPED
    assert result.reason == "spec_unconfirmed"
