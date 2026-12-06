"""Robust percentile helpers with NumPy's default linear interpolation."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike


def p50(values: ArrayLike) -> float:
    """Return the 50th percentile."""
    return float(np.percentile(np.asarray(values, dtype=np.float64), 50.0))


def p95(values: ArrayLike) -> float:
    """Return the 95th percentile."""
    return float(np.percentile(np.asarray(values, dtype=np.float64), 95.0))


def max_abs(values: ArrayLike) -> float:
    """Return the maximum absolute value (0.0 for an empty input)."""
    array = np.asarray(values, dtype=np.float64)
    if array.size == 0:
        return 0.0
    return float(np.abs(array).max())
