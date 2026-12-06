"""Acceptance tests for A4 DeltaSlope."""

import numpy as np

from tests.assertions.conftest import tolerance_rows
from vir.assertions.a04_delta_slope import evaluate
from vir.contracts.results import Status
from vir.testing.faults import scale_response
from vir.testing.synthetic import TARGET_HANDLE_ID, make_drag_trace


def _row(spec, calib, ctx):
    return tolerance_rows(spec, calib, ctx)["A4"]


def test_perfect_slope_passes(spec, ctx, calib) -> None:
    """A perfect 1:1 response has slope 1 and passes."""
    result = evaluate(make_drag_trace(), spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.PASS
    np.testing.assert_allclose(result.value, 1.0, atol=0.01)


def test_scale_095_fails(spec, ctx, calib) -> None:
    """A 0.95 response gain is a detectable regression."""
    trace = scale_response(make_drag_trace(), TARGET_HANDLE_ID, 0.95)
    result = evaluate(trace, spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.FAIL
    np.testing.assert_allclose(result.value, 0.95, atol=0.01)


def test_short_travel_skipped(spec, ctx, calib) -> None:
    """Travel below 300 px is refused rather than threshold-relaxed."""
    result = evaluate(
        make_drag_trace(travel_px=200.0), spec, _row(spec, calib, ctx), calib, ctx
    )
    assert result.status is Status.SKIPPED
    assert result.reason == "insufficient_travel"


def test_no_attenuation_bias(spec, ctx, calib) -> None:
    """Noise on observations alone does not bias the slope low."""
    row = _row(spec, calib, ctx)
    slopes = []
    for seed in range(100):
        result = evaluate(make_drag_trace(seed=seed), spec, row, calib, ctx)
        slopes.append(float(result.value))
    assert abs(float(np.mean(slopes)) - 1.0) < 0.01
