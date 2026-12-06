"""Acceptance tests for A11 PerspectiveSize."""

import pytest

from tests.assertions.conftest import tolerance_rows
from vir.assertions.a11_perspective_size import evaluate
from vir.contracts.results import Status
from vir.testing.synthetic import make_drag_trace


def _row(spec, calib, ctx):
    return tolerance_rows(spec, calib, ctx)["A11"]


def test_correct_size_passes(spec, ctx, calib) -> None:
    """A 40 px bbox at 100 px/m matches a 0.4 m handle."""
    result = evaluate(make_drag_trace(), spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.PASS
    assert result.value == pytest.approx(40.0, abs=1.0)


def test_size_off_20pct_fails(spec, ctx, calib) -> None:
    """A 20% size mismatch exceeds the relative tolerance."""
    larger = spec.model_copy(update={"expected_screen_size_m": 0.5})
    result = evaluate(make_drag_trace(), larger, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.FAIL


def test_small_handle_skipped(spec, ctx, calib) -> None:
    """Below 30 px the size cannot be judged."""
    trace = make_drag_trace(world_scale_px_per_m=50.0)
    result = evaluate(trace, spec, _row(spec, calib, ctx), calib, ctx)
    assert result.status is Status.SKIPPED
    assert result.reason == "too_small"


def test_tau_matches_formula(spec, ctx, calib) -> None:
    """tau_rel equals z * 0.7 / L_obs for L_obs = 40 px."""
    row = _row(spec, calib, ctx)
    assert row.tau == pytest.approx(0.058, abs=0.005)


def test_no_calib_skipped(spec, ctx, calib) -> None:
    """Without geometry A11 is skipped and infeasible."""
    result = evaluate(make_drag_trace(), spec, _row(spec, calib, ctx), None, ctx)
    assert result.status is Status.SKIPPED
    assert not result.feasible
