"""Coordinate conversion chain: world-free uv <-> px <-> screen."""

from __future__ import annotations

from typing import TypeAlias

import numpy as np
from numpy.typing import ArrayLike, NDArray

FloatArray: TypeAlias = NDArray[np.float64]


def _as_points(value: ArrayLike) -> FloatArray:
    array = np.asarray(value, dtype=np.float64)
    if array.ndim == 0 or array.shape[-1] != 2:
        raise ValueError(f"expected points with last dimension 2, got shape {array.shape}")
    return array


def _viewport(viewport_size: tuple[int, int]) -> FloatArray:
    width, height = viewport_size
    if width <= 0 or height <= 0:
        raise ValueError(f"viewport size must be positive, got {viewport_size}")
    return np.array([width, height], dtype=np.float64)


def uv_to_px(uv: ArrayLike, viewport_size: tuple[int, int]) -> FloatArray:
    """Convert viewport-normalized uv coordinates to viewport pixels."""
    return _as_points(uv) * _viewport(viewport_size)


def px_to_uv(px: ArrayLike, viewport_size: tuple[int, int]) -> FloatArray:
    """Convert viewport pixels to viewport-normalized uv coordinates."""
    return _as_points(px) / _viewport(viewport_size)


def client_to_screen(
    px: ArrayLike, viewport_rect: tuple[int, int, int, int]
) -> FloatArray:
    """Translate client pixels to virtual-desktop screen pixels."""
    origin = np.array(viewport_rect[:2], dtype=np.float64)
    return _as_points(px) + origin


def screen_to_client(
    px: ArrayLike, viewport_rect: tuple[int, int, int, int]
) -> FloatArray:
    """Translate virtual-desktop screen pixels to client pixels."""
    origin = np.array(viewport_rect[:2], dtype=np.float64)
    return _as_points(px) - origin
