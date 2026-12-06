"""Acceptance tests for SSIM camera stillness."""

import numpy as np

from vir.l0.stillness import check_camera_still, ssim


def _texture(seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    image = rng.integers(0, 256, size=(120, 160, 3), dtype=np.uint8)
    return image


def test_identical_images_ssim_1() -> None:
    """Identical images have SSIM 1.0."""
    image = _texture()
    assert ssim(image, image) == 1.0


def test_shifted_camera_below_threshold() -> None:
    """A 10 px camera shift breaks stillness."""
    image = _texture()
    shifted = np.roll(image, 10, axis=1)
    assert ssim(image, shifted) < 0.98
    assert not check_camera_still(image, shifted)


def test_mild_noise_still_above() -> None:
    """N(0, 2) sensor noise remains still."""
    rng = np.random.default_rng(0)
    image = _texture()
    noisy = np.clip(
        image.astype(float) + rng.normal(0.0, 2.0, image.shape), 0, 255
    ).astype(np.uint8)
    assert ssim(image, noisy) >= 0.98
    assert check_camera_still(image, noisy)


def test_check_returns_bool() -> None:
    """The stillness check returns a bool, not an exception."""
    image = _texture()
    assert isinstance(check_camera_still(image, image), bool)
