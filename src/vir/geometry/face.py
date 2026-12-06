"""Per-face calibration math: homography inversion, local scale and sigma."""

from __future__ import annotations

from typing import TypeAlias

import numpy as np
from numpy.typing import ArrayLike, NDArray

from vir.contracts.calibration import FaceCalibrationData
from vir.errors import CalibrationError
from vir.geometry.homography import apply_h

FloatArray: TypeAlias = NDArray[np.float64]
BoolArray: TypeAlias = NDArray[np.bool_]

INSIDE_PENALTY = 1.5


def homography_jacobian(H: ArrayLike, world_uv: ArrayLike) -> FloatArray:
    """Return d(px)/d(world) at world points as a stack of 2x2 Jacobians."""
    matrix = np.asarray(H, dtype=np.float64)
    points = np.asarray(world_uv, dtype=np.float64)
    if points.ndim == 0 or points.shape[-1] != 2:
        raise ValueError(f"expected points with last dimension 2, got {points.shape}")
    h11, h12, h13 = matrix[0]
    h21, h22, h23 = matrix[1]
    h31, h32 = matrix[2, 0], matrix[2, 1]
    u = points[..., 0]
    v = points[..., 1]
    w = h31 * u + h32 * v + 1.0
    if np.any(np.abs(w) < 1e-12):
        raise CalibrationError("homography denominator vanished at query point")
    n_x = h11 * u + h12 * v + h13
    n_y = h21 * u + h22 * v + h23
    w2 = w * w
    dx_du = (h11 * w - n_x * h31) / w2
    dx_dv = (h12 * w - n_x * h32) / w2
    dy_du = (h21 * w - n_y * h31) / w2
    dy_dv = (h22 * w - n_y * h32) / w2
    return np.stack(
        [
            np.stack([dx_du, dx_dv], axis=-1),
            np.stack([dy_du, dy_dv], axis=-1),
        ],
        axis=-2,
    )


def local_scale_from_homography(H: ArrayLike, world_uv: ArrayLike) -> FloatArray:
    """Return the largest singular value of the pixel-per-metre Jacobian."""
    return np.linalg.svd(homography_jacobian(H, world_uv), compute_uv=False)[..., 0]


class FaceCalibration:
    """Calibration helpers for one planar face."""

    def __init__(self, data: FaceCalibrationData) -> None:
        self.data = data
        self.H = np.asarray(data.H, dtype=np.float64)
        self.H_inv = np.linalg.inv(self.H)
        self.viewport_size = data.viewport_size
        polygon = data.hull_polygon_px
        if len(polygon) < 3:
            polygon = [(point.px[0], point.px[1]) for point in data.reference_points]
        self.hull_polygon = np.asarray(polygon, dtype=np.float64).reshape(-1, 2)

    @classmethod
    def from_data(cls, d: FaceCalibrationData) -> FaceCalibration:
        """Build a calibration helper from frozen calibration data."""
        return cls(d)

    @staticmethod
    def _points(px: ArrayLike) -> FloatArray:
        points = np.asarray(px, dtype=np.float64)
        if points.ndim == 0 or points.shape[-1] != 2:
            raise ValueError(f"expected points with last dimension 2, got {points.shape}")
        return points

    def world_to_px(self, world_uv: ArrayLike) -> FloatArray:
        """Map world-local coordinates (metres) to viewport pixels."""
        return apply_h(self.H, self._points(world_uv))

    def px_to_world(self, px: ArrayLike) -> FloatArray:
        """Map viewport pixels back to world-local coordinates (metres)."""
        return apply_h(self.H_inv, self._points(px))

    def local_scale(self, world_uv: ArrayLike) -> FloatArray:
        """Return the local px/m scale as the largest singular value of the Jacobian."""
        return local_scale_from_homography(self.H, self._points(world_uv))

    def hull_penalty(self, px: ArrayLike) -> FloatArray:
        """Return the convex-hull extrapolation penalty at each pixel point."""
        from vir.geometry.errormap import hull_penalty

        points = self._points(px)
        if len(self.hull_polygon) < 3:
            return np.full(points.shape[:-1], INSIDE_PENALTY, dtype=np.float64)
        return hull_penalty(points, self.hull_polygon)

    def is_extrapolated(self, px: ArrayLike) -> BoolArray:
        """Return whether each pixel point lies outside the reference hull."""
        from vir.geometry.errormap import is_outside

        points = self._points(px)
        if len(self.hull_polygon) < 3:
            return np.zeros(points.shape[:-1], dtype=bool)
        return is_outside(points, self.hull_polygon)

    def sigma_world(self, world_uv: ArrayLike, sigma_px: float) -> FloatArray:
        """Propagate pixel noise to world metres with hull penalty and local scale."""
        points = self._points(world_uv)
        px = self.world_to_px(points)
        scale = self.local_scale(points)
        if np.any(scale <= 0):
            raise CalibrationError("local scale must be positive")
        return self.hull_penalty(px) * sigma_px / scale

    def sigma_world_from_map(self, px: ArrayLike) -> FloatArray:
        """Query the stored error map (metres) at pixel points."""
        from vir.geometry.errormap import query_sigma_map

        return query_sigma_map(self.data.sigma_map, self._points(px))
