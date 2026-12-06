"""SSIM-based camera stillness check (11x11 Gaussian, sigma=1.5)."""

from __future__ import annotations

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter

SIGMA = 1.5
WINDOW_RADIUS = 5
TRUNCATE = WINDOW_RADIUS / SIGMA
C1 = (0.01 * 255.0) ** 2
C2 = (0.03 * 255.0) ** 2
STILL_THRESHOLD = 0.98


def _gray(image: np.ndarray) -> np.ndarray:
    array = np.asarray(image, dtype=np.float64)
    if array.ndim == 3:
        array = cv2.cvtColor(array.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float64)
    return array


def ssim(a_gray: np.ndarray, b_gray: np.ndarray) -> float:
    """Return mean structural similarity between two grayscale images."""
    a = _gray(a_gray)
    b = _gray(b_gray)
    if a.shape != b.shape:
        raise ValueError(f"image shapes differ: {a.shape} vs {b.shape}")
    mu_a = gaussian_filter(a, sigma=SIGMA, truncate=TRUNCATE)
    mu_b = gaussian_filter(b, sigma=SIGMA, truncate=TRUNCATE)
    sigma_a = gaussian_filter(a * a, sigma=SIGMA, truncate=TRUNCATE) - mu_a * mu_a
    sigma_b = gaussian_filter(b * b, sigma=SIGMA, truncate=TRUNCATE) - mu_b * mu_b
    sigma_ab = gaussian_filter(a * b, sigma=SIGMA, truncate=TRUNCATE) - mu_a * mu_b
    numerator = (2.0 * mu_a * mu_b + C1) * (2.0 * sigma_ab + C2)
    denominator = (mu_a * mu_a + mu_b * mu_b + C1) * (sigma_a + sigma_b + C2)
    return float(np.mean(numerator / denominator))


def check_camera_still(ref: np.ndarray, cur: np.ndarray) -> bool:
    """Return whether the camera is still enough to trust this round."""
    return ssim(ref, cur) >= STILL_THRESHOLD
