"""Acceptance tests for pHash."""

import numpy as np

from vir.perception.hash import hash_distance, phash64


def test_phash_identical_crop_zero_distance() -> None:
    """A crop has zero distance from itself."""
    rng = np.random.default_rng(0)
    crop = rng.integers(0, 256, size=(40, 40, 3), dtype=np.uint8)
    digest = phash64(crop)
    assert len(digest) == 16
    assert hash_distance(digest, digest) == 0.0


def test_phash_small_noise_distance_lt_0_1() -> None:
    """Small pixel noise barely changes the hash."""
    rng = np.random.default_rng(0)
    base = rng.integers(0, 256, size=(64, 64, 3), dtype=np.uint8)
    noisy = np.clip(base.astype(float) + rng.normal(0.0, 2.0, base.shape), 0, 255).astype(np.uint8)
    assert hash_distance(phash64(base), phash64(noisy)) < 0.1
