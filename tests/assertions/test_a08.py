"""Acceptance tests for A8 AxisLocked."""

from tests.assertions.conftest import tolerance_rows
from vir.assertions.a08_axis_locked import evaluate
from vir.contracts.results import Status
from vir.geometry.face import FaceCalibration
from vir.testing.faults import cross_axis
from vir.testing.synthetic import TARGET_HANDLE_ID, make_calibration, make_drag_trace


def _row(spec, calib, ctx):
    return tolerance_rows(spec, calib, ctx)["A8"]


def test_cross_axis_60mm_fails(spec, ctx, calib) -> None:
    """A 60 mm cross-axis displacement exceeds the derived world tolerance."""
    trace = cross_axis(make_drag_trace(), TARGET_HANDLE_ID, 6.0)
    result = evaluate(trace, spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.FAIL
    assert result.value >= 0.05


def test_axis_noise_passes(spec, ctx, calib) -> None:
    """A perfect axis-locked drag passes."""
    result = evaluate(make_drag_trace(), spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.PASS


def test_no_calib_skipped(spec, ctx, calib) -> None:
    """Without geometry, A8 is explicitly skipped and infeasible."""
    result = evaluate(make_drag_trace(), spec, _row(spec, calib, ctx), None, ctx)
    assert result.status is Status.SKIPPED
    assert result.reason == "geometry_unavailable"
    assert not result.feasible


def test_extrapolated_skipped(spec, ctx, calib) -> None:
    """A handle outside the reference hull is refused."""
    data = calib.model_copy(deep=True)
    data.hull_polygon_px = [(0.0, 0.0), (10.0, 0.0), (0.0, 10.0)]
    face = FaceCalibration.from_data(data)
    result = evaluate(make_drag_trace(), spec, _row(spec, calib, ctx), face, ctx)
    assert result.status is Status.SKIPPED
    assert result.reason == "extrapolated"


def test_front_calibration_usable(spec, ctx) -> None:
    """A full-validity front-facing calibration supports A8."""
    calib = make_calibration((1280, 720), 100.0, perspective=False).faces[0]
    result = evaluate(make_drag_trace(), spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.PASS
