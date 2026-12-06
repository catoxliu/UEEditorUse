"""Acceptance tests for A9 Clamped."""


from tests.assertions.conftest import tolerance_rows
from vir.assertions.a09_clamped import evaluate
from vir.contracts.results import Status
from vir.testing.synthetic import TARGET_HANDLE_ID, make_drag_trace


def _row(spec, calib, ctx):
    return tolerance_rows(spec, calib, ctx)["A9"]


def _clamp_trace(limit_u: float):
    trace = make_drag_trace().model_copy(deep=True)
    width, height = trace.meta.viewport_rect[2:]
    clamp_px = 100.0 + 100.0 * limit_u
    for frame in trace.observations:
        if frame.t < trace.phases.press_t:
            continue
        for observation in frame.observations:
            if observation.id != TARGET_HANDLE_ID or observation.uv is None:
                continue
            x = observation.uv[0] * width
            if x <= clamp_px:
                continue
            y = observation.uv[1] * height
            observation.uv = (clamp_px / width, y / height)
            x0, y0, x1, y1 = observation.bbox
            half_w = (x1 - x0) / 2
            half_h = (y1 - y0) / 2
            observation.bbox = (
                clamp_px / width - half_w,
                y / height - half_h,
                clamp_px / width + half_w,
                y / height + half_h,
            )
    return trace


def test_clamped_at_limit_passes(spec, ctx, calib) -> None:
    """Stopping exactly at the declared limit passes both criteria."""
    result = evaluate(_clamp_trace(3.5), spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.PASS
    assert result.value["extreme"] < 1e-6


def test_overshoot_90mm_fails(spec, ctx, calib) -> None:
    """A 90 mm overshoot beyond the limit is a regression."""
    result = evaluate(_clamp_trace(3.59), spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.FAIL
    assert result.value["extreme"] >= 0.08


def test_never_reached_skipped(spec, ctx, calib) -> None:
    """A drag that never stabilizes at the limit is skipped explicitly."""
    result = evaluate(make_drag_trace(), spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.SKIPPED
    assert result.reason == "limit_not_reached"


def test_no_limit_spec_skipped(spec, ctx, calib) -> None:
    """Missing limit data cannot be judged."""
    unconfirmed = spec.model_copy(update={"limit_min_m": None, "limit_max_m": None})
    result = evaluate(make_drag_trace(), unconfirmed, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.SKIPPED
    assert result.reason == "spec_unconfirmed"


def test_no_calib_skipped(spec, ctx, calib) -> None:
    """Without geometry A9 is skipped and infeasible."""
    result = evaluate(make_drag_trace(), spec, _row(spec, calib, ctx), None, ctx)
    assert result.status is Status.SKIPPED
    assert not result.feasible
