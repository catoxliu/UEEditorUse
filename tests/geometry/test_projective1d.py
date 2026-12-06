"""Acceptance tests for the 1D projective transform."""

import numpy as np
import pytest

from vir.errors import CalibrationError
from vir.geometry.projective1d import apply_1d, invert_1d, solve_projective_1d

TRUE_ABC = (1.3, 0.2, 0.15)


def test_exact_3pt_recovery() -> None:
    """Three exact correspondences recover (a, b, c)."""
    t = np.array([0.0, 1.0, 3.0])
    x = apply_1d(TRUE_ABC, t)
    solved = solve_projective_1d(t, x)
    np.testing.assert_allclose(solved, TRUE_ABC, atol=1e-8, rtol=0)


def test_invert_roundtrip() -> None:
    """apply followed by invert restores t."""
    t = np.linspace(0.1, 2.5, 7)
    x = apply_1d(TRUE_ABC, t)
    np.testing.assert_allclose(invert_1d(TRUE_ABC, x), t, atol=1e-12, rtol=0)


def test_degenerate_repeated_points_rejected() -> None:
    """Repeated t values are rejected."""
    with pytest.raises(CalibrationError):
        solve_projective_1d([0.0, 0.0, 1.0], [0.0, 0.1, 0.2])


def test_too_few_points_rejected() -> None:
    """Fewer than three correspondences are rejected."""
    with pytest.raises(CalibrationError):
        solve_projective_1d([0.0, 1.0], [0.0, 1.0])


def test_noisy_5pt() -> None:
    """Noisy correspondences invert with sub-0.5 px error."""
    rng = np.random.default_rng(0)
    t = np.linspace(0.0, 1.0, 5)
    x = apply_1d(TRUE_ABC, t) + rng.normal(0.0, 0.3, size=t.shape)
    solved = solve_projective_1d(t, x)
    error = np.abs(invert_1d(solved, x) - t)
    assert error.max() < 0.5
