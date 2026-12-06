"""Homography estimation with Hartley normalization and DLT."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np
from numpy.typing import ArrayLike, NDArray

from vir.errors import CalibrationError

FloatArray = NDArray[np.float64]

MIN_TRIANGLE_AREA_PX2 = 100.0
MIN_TRIANGLE_AREA_WORLD_M2 = 1e-6
MIN_H33 = 1e-9
MIN_DET = 1e-12


def _as_points(points: ArrayLike, name: str) -> FloatArray:
    array = np.asarray(points, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 2:
        raise CalibrationError(f"{name} must have shape (N, 2), got {array.shape}")
    return array


@dataclass(frozen=True)
class HomographySolution:
    """Solved world-to-pixel homography and its DLT conditioning."""

    H: FloatArray
    condition_number: float


def hartley_normalize(pts: ArrayLike) -> tuple[FloatArray, FloatArray]:
    """Normalize points to zero centroid and mean distance sqrt(2)."""
    points = _as_points(pts, "pts")
    if len(points) == 0:
        raise CalibrationError("cannot normalize an empty point set")
    centroid = points.mean(axis=0)
    distances = np.linalg.norm(points - centroid, axis=1)
    mean_distance = float(distances.mean())
    if mean_distance <= 1e-12:
        raise CalibrationError("degenerate point set: all points coincide")
    scale = np.sqrt(2.0) / mean_distance
    T = np.array(
        [
            [scale, 0.0, -scale * centroid[0]],
            [0.0, scale, -scale * centroid[1]],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )
    homogeneous = np.column_stack([points, np.ones(len(points))])
    normalized = (T @ homogeneous.T).T[:, :2]
    return normalized, T


def _check_triangles(points: FloatArray, min_area: float, domain: str) -> None:
    for triple in combinations(range(len(points)), 3):
        a, b, c = points[list(triple)]
        ab = b - a
        ac = c - a
        area = 0.5 * abs(ab[0] * ac[1] - ab[1] * ac[0])
        if area < min_area:
            raise CalibrationError(
                f"degenerate {domain} point set: triangle {triple} area {area:.3g} "
                f"< {min_area:g}"
            )


def solve_homography(world_pts: ArrayLike, px_pts: ArrayLike) -> HomographySolution:
    """Solve the world(m) -> pixel homography from at least four correspondences."""
    world = _as_points(world_pts, "world_pts")
    px = _as_points(px_pts, "px_pts")
    if len(world) != len(px):
        raise CalibrationError("world_pts and px_pts must have the same length")
    if len(world) < 4:
        raise CalibrationError(f"need at least 4 correspondences, got {len(world)}")

    _check_triangles(world, MIN_TRIANGLE_AREA_WORLD_M2, "world")
    _check_triangles(px, MIN_TRIANGLE_AREA_PX2, "px")

    normalized_world, T_world = hartley_normalize(world)
    normalized_px, T_px = hartley_normalize(px)

    rows: list[list[float]] = []
    for (u, v), (x, y) in zip(normalized_world, normalized_px, strict=True):
        rows.append([-u, -v, -1.0, 0.0, 0.0, 0.0, x * u, x * v, x])
        rows.append([0.0, 0.0, 0.0, -u, -v, -1.0, y * u, y * v, y])
    A = np.asarray(rows, dtype=np.float64)

    _, singular_values, Vt = np.linalg.svd(A, full_matrices=True)
    condition_number = float(singular_values[0] / singular_values[7])
    h = Vt[-1]
    Hn = h.reshape(3, 3)

    H = np.linalg.inv(T_px) @ Hn @ T_world
    h33 = float(H[2, 2])
    if abs(h33) < MIN_H33:
        raise CalibrationError(f"degenerate homography: |h33| = {abs(h33):.3g}")
    H = H / h33
    determinant = float(np.linalg.det(H))
    if abs(determinant) < MIN_DET:
        raise CalibrationError(f"degenerate homography: |det(H)| = {abs(determinant):.3g}")
    return HomographySolution(H=H, condition_number=condition_number)


def apply_h(H: ArrayLike, pts: ArrayLike) -> FloatArray:
    """Apply a 3x3 homography to points and divide by the homogeneous coordinate."""
    matrix = np.asarray(H, dtype=np.float64)
    if matrix.shape != (3, 3):
        raise CalibrationError(f"H must be 3x3, got {matrix.shape}")
    points = np.asarray(pts, dtype=np.float64)
    if points.ndim == 0 or points.shape[-1] != 2:
        raise ValueError(f"expected points with last dimension 2, got {points.shape}")
    homogeneous = np.concatenate([points, np.ones(points.shape[:-1] + (1,))], axis=-1)
    projected = homogeneous @ matrix.T
    w = projected[..., 2]
    if np.any(np.abs(w) < 1e-12):
        raise CalibrationError("homography maps a point to infinity")
    return projected[..., :2] / w[..., None]
