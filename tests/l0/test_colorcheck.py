"""Acceptance tests for color consistency."""

import numpy as np
import pytest

from vir.errors import VirError
from vir.l0.colorcheck import check_color, require_color


def _patches() -> list[tuple[tuple[int, int, int, int], tuple[int, int, int]]]:
    return [
        ((10, 10, 20, 20), (255, 0, 0)),
        ((40, 10, 20, 20), (0, 128, 64)),
        ((70, 10, 20, 20), (32, 64, 96)),
    ]


def _image(patches) -> np.ndarray:
    image = np.zeros((80, 120, 3), dtype=np.uint8)
    for rect, color in patches:
        x, y, width, height = rect
        image[y : y + height, x : x + width] = color
    return image


def test_exact_patches_pass() -> None:
    """Exact patch colors pass with zero error."""
    patches = _patches()
    result = check_color(_image(patches), patches)
    assert result.passed
    assert result.per_patch_errors == [0.0, 0.0, 0.0]


def test_gamma_shifted_fails() -> None:
    """A gamma-2.2 mismatch is rejected."""
    patches = _patches()
    image = _image(patches)
    for rect, color in patches:
        x, y, width, height = rect
        shifted = tuple(int(round(255.0 * (value / 255.0) ** (1.0 / 2.2))) for value in color)
        image[y : y + height, x : x + width] = shifted
    result = check_color(image, patches)
    assert not result.passed
    with pytest.raises(VirError, match="color consistency failed"):
        require_color(image, patches)


def test_result_contains_per_patch_errors() -> None:
    """Each patch reports its own maximum relative error."""
    patches = _patches()
    image = _image(patches)
    image[10:30, 10:30] = (255, 5, 0)
    result = check_color(image, patches)
    assert len(result.per_patch_errors) == len(patches)
    assert result.per_patch_errors[0] > 0.0
    assert result.per_patch_errors[1] == 0.0
