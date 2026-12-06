"""Ordinary least squares slope with analytic standard error."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike


def ols_slope(x: ArrayLike, y: ArrayLike) -> tuple[float, float]:
    """Return the OLS slope and the standard error of that slope."""
    x_values = np.asarray(x, dtype=np.float64)
    y_values = np.asarray(y, dtype=np.float64)
    if x_values.ndim != 1 or y_values.ndim != 1:
        raise ValueError("x and y must be 1D")
    if len(x_values) != len(y_values):
        raise ValueError("x and y must have the same length")
    count = len(x_values)
    if count < 2:
        raise ValueError("at least two points are required")

    x_mean = float(x_values.mean())
    y_mean = float(y_values.mean())
    centered_x = x_values - x_mean
    sxx = float(centered_x @ centered_x)
    if sxx <= 1e-18:
        raise ValueError("x values have zero variance")
    slope = float(centered_x @ (y_values - y_mean) / sxx)
    intercept = y_mean - slope * x_mean

    if count == 2:
        return slope, 0.0

    residuals = y_values - (intercept + slope * x_values)
    sigma_resid = float(np.sqrt(residuals @ residuals / (count - 2)))
    standard_error = sigma_resid / float(np.sqrt(sxx))
    return slope, standard_error
