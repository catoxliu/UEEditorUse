"""Acceptance tests for homography solving."""

import numpy as np
import pytest

from vir.errors import CalibrationError
from vir.geometry.homography import (
    HomographySolution,
    apply_h,
    hartley_normalize,
    solve_homography,
)

H_TRUE = np.array(
    [
        [120.0, 20.0, 100.0],
        [10.0, 110.0, 50.0],
        [0.01, 0.005, 1.0],
    ],
    dtype=np.float64,
)
WORLD = np.array(
    [[0.0, 0.0], [4.0, 0.0], [4.0, 3.0], [0.0, 3.0]],
    dtype=np.float64,
)


def test_exact_4pt_recovery() -> None:
    """Four exact correspondences recover the generating homography."""
    px = apply_h(H_TRUE, WORLD)
    solution = solve_homography(WORLD, px)
    relative = np.abs((solution.H - H_TRUE) / H_TRUE)
    assert relative.max() < 1e-8
    assert isinstance(solution, HomographySolution)


def test_noisy_6pt() -> None:
    """Six noisy correspondences reproject with sub-0.5 px RMS."""
    rng = np.random.default_rng(0)
    world = np.vstack([WORLD, [[1.0, 1.0], [3.0, 2.0]]])
    clean = apply_h(H_TRUE, world)
    noisy = clean + rng.normal(0.0, 0.3, size=clean.shape)
    solution = solve_homography(world, noisy)
    residual = apply_h(solution.H, world) - noisy
    rms = float(np.sqrt(np.mean(np.sum(residual**2, axis=1))))
    assert rms < 0.5


def test_collinear_rejected() -> None:
    """A collinear point set raises CalibrationError."""
    world = np.array([[0.0, 0.0], [1.0, 1.0], [2.0, 2.0], [3.0, 3.0]])
    px = np.array([[0.0, 0.0], [10.0, 10.0], [20.0, 20.0], [30.0, 30.0]])
    with pytest.raises(CalibrationError):
        solve_homography(world, px)


def test_too_few_points_rejected() -> None:
    """Fewer than four correspondences raise CalibrationError."""
    with pytest.raises(CalibrationError):
        solve_homography(WORLD[:3], apply_h(H_TRUE, WORLD[:3]))


def test_h33_normalized() -> None:
    """The returned homography is normalized with h33 == 1."""
    solution = solve_homography(WORLD, apply_h(H_TRUE, WORLD))
    assert solution.H[2, 2] == pytest.approx(1.0, abs=1e-12)


def test_condition_number_finite() -> None:
    """Conditioning is the finite normalized-DLT sigma1/sigma8 ratio."""
    solution = solve_homography(WORLD, apply_h(H_TRUE, WORLD))
    assert np.isfinite(solution.condition_number)
    assert solution.condition_number >= 1.0


def test_hartley_normalize_centroid_and_scale() -> None:
    """Normalized points have near-zero centroid and mean radius sqrt(2)."""
    normalized, T = hartley_normalize(WORLD)
    np.testing.assert_allclose(normalized.mean(axis=0), 0.0, atol=1e-12)
    mean_radius = np.linalg.norm(normalized, axis=1).mean()
    assert mean_radius == pytest.approx(np.sqrt(2.0), abs=1e-12)
    assert T.shape == (3, 3)
