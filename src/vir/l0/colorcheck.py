"""Color consistency check between measured patches and expected sRGB."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from vir.errors import VirError

MAX_RELATIVE_ERROR = 0.02
SCALE = 255.0


@dataclass(frozen=True)
class ColorCheckResult:
    """Per-patch color deviations and overall pass flag."""

    passed: bool
    per_patch_errors: list[float]


def check_color(
    img: np.ndarray, patches: list[tuple[tuple[int, int, int, int], tuple[int, int, int]]]
) -> ColorCheckResult:
    """Compare each patch's mean RGB with the expected color."""
    image = np.asarray(img)
    if image.ndim != 3 or image.shape[2] != 3:
        raise VirError("color check requires an RGB image")
    errors: list[float] = []
    for rect, expected in patches:
        x, y, width, height = rect
        if width <= 0 or height <= 0:
            raise VirError(f"patch rect must be positive, got {rect}")
        patch = image[y : y + height, x : x + width].astype(np.float64)
        if patch.size == 0:
            raise VirError(f"patch rect outside image: {rect}")
        measured = patch.reshape(-1, 3).mean(axis=0)
        expected_array = np.asarray(expected, dtype=np.float64)
        relative = np.abs(measured - expected_array) / SCALE
        errors.append(float(np.max(relative)))
    return ColorCheckResult(
        passed=all(error < MAX_RELATIVE_ERROR for error in errors),
        per_patch_errors=errors,
    )


def require_color(
    img: np.ndarray, patches: list[tuple[tuple[int, int, int, int], tuple[int, int, int]]]
) -> ColorCheckResult:
    """Run the color check and refuse to continue when it fails."""
    result = check_color(img, patches)
    if not result.passed:
        raise VirError(f"color consistency failed: {result.per_patch_errors}")
    return result
