"""Convex-hull extrapolation penalties and sigma error maps."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.spatial import ConvexHull, QhullError

from vir.contracts.calibration import SigmaMapData
from vir.errors import CalibrationError
from vir.geometry.face import local_scale_from_homography
from vir.geometry.homography import apply_h, solve_homography

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]

INSIDE_PENALTY = 1.5
OUTSIDE_NEAR_PENALTY = 4.0
OUTSIDE_FAR_PENALTY = 8.0
SIGMA_GRID_SIZE = 32
BBOX_EXPANSION = 0.10
MC_SAMPLES = 1000
MC_SEED = 0


def _as_points(points: ArrayLike) -> FloatArray:
    array = np.asarray(points, dtype=np.float64)
    if array.ndim == 0 or array.shape[-1] != 2:
        raise ValueError(f"expected points with last dimension 2, got {array.shape}")
    return array


def _as_polygon(polygon: ArrayLike) -> FloatArray:
    points = _as_points(polygon)
    if points.ndim != 2 or len(points) < 3:
        raise CalibrationError("hull polygon requires at least 3 vertices")
    signed_area = 0.5 * np.sum(
        points[:, 0] * np.roll(points[:, 1], -1) - np.roll(points[:, 0], -1) * points[:, 1]
    )
    if abs(signed_area) < 1e-12:
        raise CalibrationError("hull polygon is degenerate")
    if signed_area < 0:
        points = points[::-1]
    return points


def convex_hull(points_px: ArrayLike) -> FloatArray:
    """Return convex-hull vertices of pixel points in counter-clockwise order."""
    points = _as_points(points_px)
    if points.ndim != 2 or len(points) < 3:
        raise CalibrationError("convex hull requires at least 3 points")
    try:
        hull = ConvexHull(points)
    except QhullError as exc:
        raise CalibrationError("convex hull is degenerate") from exc
    return _as_polygon(points[hull.vertices])


def hull_span(polygon: ArrayLike) -> float:
    """Return the maximum pairwise distance (diameter) of the hull polygon."""
    points = _as_polygon(polygon)
    deltas = points[:, None, :] - points[None, :, :]
    return float(np.linalg.norm(deltas, axis=-1).max())


def is_outside(points_px: ArrayLike, polygon: ArrayLike) -> BoolArray:
    """Return a boolean mask of points outside the convex polygon (boundary is inside)."""
    points = _as_points(points_px)
    polygon_points = _as_polygon(polygon)
    result = np.zeros(points.shape[:-1], dtype=bool)
    flat = points.reshape(-1, 2)
    for index, point in enumerate(flat):
        if not _point_inside(point, polygon_points):
            result.reshape(-1)[index] = True
    return result


def _point_inside(point: FloatArray, polygon: FloatArray, tolerance: float = 1e-9) -> bool:
    for index in range(len(polygon)):
        a = polygon[index]
        b = polygon[(index + 1) % len(polygon)]
        edge = b - a
        cross = edge[0] * (point[1] - a[1]) - edge[1] * (point[0] - a[0])
        if cross < -tolerance:
            return False
    return True


def _point_segment_distance(point: FloatArray, a: FloatArray, b: FloatArray) -> float:
    ab = b - a
    denominator = float(ab @ ab)
    if denominator <= 1e-18:
        return float(np.linalg.norm(point - a))
    t = float((point - a) @ ab / denominator)
    t = min(max(t, 0.0), 1.0)
    return float(np.linalg.norm(point - (a + t * ab)))


def distance_to_hull(points_px: ArrayLike, polygon: ArrayLike) -> FloatArray:
    """Return each point's distance to the hull boundary (zero inside)."""
    points = _as_points(points_px)
    polygon_points = _as_polygon(polygon)
    flat = points.reshape(-1, 2)
    result = np.zeros(len(flat), dtype=np.float64)
    for index, point in enumerate(flat):
        if _point_inside(point, polygon_points):
            continue
        result[index] = min(
            _point_segment_distance(
                point,
                polygon_points[i],
                polygon_points[(i + 1) % len(polygon_points)],
            )
            for i in range(len(polygon_points))
        )
    return result.reshape(points.shape[:-1])


def hull_penalty(points_px: ArrayLike, polygon: ArrayLike) -> FloatArray:
    """Return 1.5 inside, 4.0 within one hull span outside, else 8.0."""
    points = _as_points(points_px)
    polygon_points = _as_polygon(polygon)
    span = hull_span(polygon_points)
    outside = distance_to_hull(points, polygon_points)
    mask = outside > 0.0
    penalties = np.full(points.shape[:-1], INSIDE_PENALTY, dtype=np.float64)
    penalties = np.where(mask & (outside <= span), OUTSIDE_NEAR_PENALTY, penalties)
    penalties = np.where(mask & (outside > span), OUTSIDE_FAR_PENALTY, penalties)
    return penalties


def _grid_points(
    reference_px: FloatArray, grid_size: int
) -> tuple[FloatArray, tuple[float, float], tuple[float, float]]:
    minimum = reference_px.min(axis=0)
    maximum = reference_px.max(axis=0)
    extent = maximum - minimum
    if np.any(extent <= 0):
        raise CalibrationError("reference points must span a non-zero pixel box")
    margin = BBOX_EXPANSION * extent
    origin = minimum - margin
    size = extent + 2.0 * margin
    cell = size / (grid_size - 1)
    xs = origin[0] + np.arange(grid_size) * cell[0]
    ys = origin[1] + np.arange(grid_size) * cell[1]
    xx, yy = np.meshgrid(xs, ys)
    grid = np.stack([xx, yy], axis=-1)
    return grid, (float(origin[0]), float(origin[1])), (float(cell[0]), float(cell[1]))


def analytic_sigma_world(H: ArrayLike, grid_px: FloatArray, sigma_px: float) -> FloatArray:
    """First-order sigma in metres on a pixel grid."""
    matrix = np.asarray(H, dtype=np.float64)
    world = apply_h(np.linalg.inv(matrix), grid_px)
    scale = local_scale_from_homography(matrix, world)
    if np.any(scale <= 0):
        raise CalibrationError("local scale must be positive")
    return sigma_px / scale


def monte_carlo_sigma_world(
    H: ArrayLike,
    reference_px: ArrayLike,
    grid_px: ArrayLike,
    sigma_px: float,
    samples: int = MC_SAMPLES,
    seed: int = MC_SEED,
) -> FloatArray:
    """Estimate per-grid world-coordinate sigma by perturbing and re-solving H."""
    matrix = np.asarray(H, dtype=np.float64)
    references = _as_points(reference_px)
    grid = _as_points(grid_px)
    if samples <= 0:
        raise ValueError("samples must be positive")
    world_references = apply_h(np.linalg.inv(matrix), references)
    rng = np.random.default_rng(seed)
    estimates = np.empty((samples, *grid.shape[:-1], 2), dtype=np.float64)
    for index in range(samples):
        noisy = references + rng.normal(0.0, sigma_px, size=references.shape)
        solved = solve_homography(world_references, noisy)
        estimates[index] = apply_h(np.linalg.inv(solved.H), grid)
    std = estimates.std(axis=0)
    return np.hypot(std[..., 0], std[..., 1])


def build_sigma_map(
    H: ArrayLike,
    reference_px: ArrayLike,
    sigma_px: float,
    mc_samples: int = 0,
    seed: int = MC_SEED,
    grid_size: int = SIGMA_GRID_SIZE,
) -> SigmaMapData:
    """Build the 32x32 sigma map: min(first-order, MC) times hull penalty."""
    matrix = np.asarray(H, dtype=np.float64)
    references = _as_points(reference_px)
    if grid_size < 2:
        raise ValueError("grid_size must be at least 2")
    if mc_samples < 0:
        raise ValueError("mc_samples must be non-negative")
    polygon = convex_hull(references)
    grid_px, origin, cell = _grid_points(references, grid_size)
    analytic = analytic_sigma_world(matrix, grid_px, sigma_px)
    if mc_samples > 0:
        monte_carlo = monte_carlo_sigma_world(
            matrix, references, grid_px, sigma_px, samples=mc_samples, seed=seed
        )
        values = np.minimum(analytic, monte_carlo)
    else:
        values = analytic
    values = values * hull_penalty(grid_px, polygon)
    return SigmaMapData(
        origin_px=origin,
        cell_px=cell,
        grid=values.tolist(),
    )


def query_sigma_map(data: SigmaMapData, px: ArrayLike) -> FloatArray:
    """Bilinearly interpolate a sigma map at pixel points."""
    points = _as_points(px)
    grid = np.asarray(data.grid, dtype=np.float64)
    if grid.ndim != 2:
        raise ValueError("sigma map grid must be 2D")
    rows, columns = grid.shape
    origin = np.asarray(data.origin_px, dtype=np.float64)
    cell = np.asarray(data.cell_px, dtype=np.float64)
    if np.any(cell <= 0):
        raise ValueError("sigma map cell size must be positive")

    coordinates = (points - origin) / cell
    x = np.clip(coordinates[..., 0], 0.0, columns - 1)
    y = np.clip(coordinates[..., 1], 0.0, rows - 1)
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    x1 = np.minimum(x0 + 1, columns - 1)
    y1 = np.minimum(y0 + 1, rows - 1)
    fx = x - x0
    fy = y - y0

    top = grid[y0, x0] * (1.0 - fx) + grid[y0, x1] * fx
    bottom = grid[y1, x0] * (1.0 - fx) + grid[y1, x1] * fx
    return top * (1.0 - fy) + bottom * fy
