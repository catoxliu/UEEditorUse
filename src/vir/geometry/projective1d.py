"""1D projective transform used for edge-local measurements."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike, NDArray

from vir.errors import CalibrationError

FloatArray = NDArray[np.float64]
ABC = tuple[float, float, float]


def _as_vector(values: ArrayLike, name: str) -> FloatArray:
    array = np.asarray(values, dtype=np.float64)
    if array.ndim != 1:
        raise ValueError(f"{name} must be 1D, got shape {array.shape}")
    return array


def _normalize_1d(values: FloatArray) -> tuple[FloatArray, FloatArray, float]:
    """Return centered/scaled values plus the affine matrix mapping raw -> normalized."""
    center = float(values.mean())
    spread = float(np.abs(values - center).mean())
    if spread <= 1e-12:
        raise CalibrationError("degenerate 1D point set: zero spread")
    normalized = (values - center) / spread
    A = np.array([[1.0 / spread, -center / spread], [0.0, 1.0]], dtype=np.float64)
    return normalized, A, spread


def solve_projective_1d(t: ArrayLike, x: ArrayLike) -> ABC:
    """Solve ``x = (a*t + b) / (c*t + 1)`` from at least three correspondences."""
    raw_t = _as_vector(t, "t")
    raw_x = _as_vector(x, "x")
    if len(raw_t) != len(raw_x):
        raise CalibrationError("t and x must have the same length")
    if len(raw_t) < 3:
        raise CalibrationError(f"need at least 3 correspondences, got {len(raw_t)}")
    for i in range(len(raw_t)):
        for j in range(i + 1, len(raw_t)):
            if abs(raw_t[i] - raw_t[j]) <= 1e-9:
                raise CalibrationError("degenerate 1D point set: repeated t values")

    t_n, A_t, _ = _normalize_1d(raw_t)
    x_n, A_x, _ = _normalize_1d(raw_x)

    A = np.column_stack([t_n, np.ones_like(t_n), -x_n * t_n])
    (a_n, b_n, c_n), *_ = np.linalg.lstsq(A, x_n, rcond=None)
    M_n = np.array([[a_n, b_n], [c_n, 1.0]], dtype=np.float64)

    # x = A_x^-1 * M_n * A_t * t
    A_x_inv = np.linalg.inv(A_x)
    M = A_x_inv @ M_n @ A_t
    if abs(M[1, 1]) < 1e-12:
        raise CalibrationError("degenerate 1D transform: zero denominator constant")
    M = M / M[1, 1]
    return float(M[0, 0]), float(M[0, 1]), float(M[1, 0])


def apply_1d(abc: ABC, t: ArrayLike) -> FloatArray:
    """Apply ``x = (a*t + b) / (c*t + 1)``."""
    a, b, c = abc
    values = np.asarray(t, dtype=np.float64)
    denominator = c * values + 1.0
    if np.any(np.abs(denominator) < 1e-12):
        raise CalibrationError("1D transform maps a point to infinity")
    return (a * values + b) / denominator


def invert_1d(abc: ABC, x: ArrayLike) -> FloatArray:
    """Invert ``x = (a*t + b) / (c*t + 1)`` for t."""
    a, b, c = abc
    values = np.asarray(x, dtype=np.float64)
    denominator = values * c - a
    if np.any(np.abs(denominator) < 1e-12):
        raise CalibrationError("1D transform inversion is singular at input")
    return (b - values) / denominator
