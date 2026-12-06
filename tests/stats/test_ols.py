"""Acceptance tests for OLS and robust statistics."""

import numpy as np
import pytest

from vir.stats.ols import ols_slope
from vir.stats.robust import max_abs, p50, p95


def test_slope_exact_noiseless() -> None:
    """A noiseless unit-slope line yields slope 1 and SE near zero."""
    x = np.linspace(0.0, 10.0, 21)
    slope, standard_error = ols_slope(x, x)
    assert slope == pytest.approx(1.0, abs=1e-12)
    assert standard_error == pytest.approx(0.0, abs=1e-12)


def test_slope_se_shrinks_with_travel() -> None:
    """Doubling travel roughly halves the slope standard error."""
    x_short = np.linspace(0.0, 10.0, 20)
    x_long = np.linspace(0.0, 20.0, 20)
    residuals = np.sin(np.linspace(0.0, 3.0, 20))
    _, se_short = ols_slope(x_short, x_short + residuals)
    _, se_long = ols_slope(x_long, x_long + residuals)
    assert se_long / se_short == pytest.approx(0.5, rel=0.1)


def test_percentiles_known_values() -> None:
    """Percentiles use linear interpolation; max_abs ignores sign."""
    values = np.array([0.0, 10.0, 20.0, 30.0, 40.0])
    assert p50(values) == pytest.approx(20.0)
    assert p95(values) == pytest.approx(38.0)
    assert max_abs(np.array([-5.0, 3.0])) == pytest.approx(5.0)


def test_zero_variance_rejected() -> None:
    """A constant x vector cannot define a slope."""
    with pytest.raises(ValueError, match="zero variance"):
        ols_slope(np.ones(5), np.arange(5.0))
