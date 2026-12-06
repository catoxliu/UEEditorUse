"""Acceptance tests for hull penalties and sigma error maps."""

import numpy as np
import pytest

from vir.contracts.calibration import FaceCalibrationData, SigmaMapData
from vir.errors import CalibrationError
from vir.geometry.errormap import (
    analytic_sigma_world,
    build_sigma_map,
    convex_hull,
    hull_penalty,
    hull_span,
    is_outside,
    monte_carlo_sigma_world,
    query_sigma_map,
)
from vir.geometry.face import FaceCalibration

SQUARE = np.array([[100.0, 100.0], [500.0, 100.0], [500.0, 500.0], [100.0, 500.0]])
H_FLAT = np.array([[100.0, 0.0, 0.0], [0.0, 100.0, 0.0], [0.0, 0.0, 1.0]])
H_PERSPECTIVE = np.array(
    [[150.0, 0.0, 0.0], [0.0, 150.0, 0.0], [0.12, 0.01, 1.0]], dtype=np.float64
)


def _face(H: np.ndarray) -> FaceCalibrationData:
    return FaceCalibrationData(
        face_id="wall_front",
        H=H.tolist(),
        viewport_size=(1280, 720),
        reference_points=[],
        condition_number=2.0,
        heldout_residual_px_max=0.2,
        heldout_residual_world_max_m=0.002,
        sigma_p=0.2,
        sigma_H_rel=0.001,
        hull_polygon_px=[tuple(point) for point in SQUARE],
        sigma_map=SigmaMapData(origin_px=(0.0, 0.0), cell_px=(1.0, 1.0), grid=[[0.1]]),
        edges_1d=[],
        validity="full",
        gate_failures=[],
    )


def test_penalty_inside_is_1_5() -> None:
    """Points inside the hull receive penalty 1.5."""
    points = np.array([[200.0, 200.0], [100.0, 100.0], [300.0, 450.0]])
    np.testing.assert_allclose(hull_penalty(points, SQUARE), 1.5)
    assert not is_outside(points, SQUARE).any()


def test_penalty_outside_4_and_8() -> None:
    """Near extrapolation is 4.0; beyond one hull span it becomes 8.0."""
    span = hull_span(convex_hull(SQUARE))
    near = np.array([[500.0 + 0.5 * span, 300.0]])
    far = np.array([[500.0 + 1.5 * span, 300.0]])
    np.testing.assert_allclose(hull_penalty(near, SQUARE), 4.0)
    np.testing.assert_allclose(hull_penalty(far, SQUARE), 8.0)


def test_extrapolation_flag() -> None:
    """Outside points are flagged as extrapolated."""
    points = np.array([[200.0, 200.0], [50.0, 300.0]])
    np.testing.assert_array_equal(is_outside(points, SQUARE), [False, True])


def test_sigma_map_grid_shape() -> None:
    """The error map is a 32x32 grid covering an expanded hull bbox."""
    data = build_sigma_map(H_FLAT, SQUARE, sigma_px=0.2)
    assert len(data.grid) == 32
    assert all(len(row) == 32 for row in data.grid)
    np.testing.assert_allclose(data.origin_px, [60.0, 60.0])


def test_sigma_map_query_bilinear() -> None:
    """Map queries reproduce exact grid values at grid nodes."""
    data = SigmaMapData(
        origin_px=(0.0, 0.0),
        cell_px=(10.0, 10.0),
        grid=[[1.0, 2.0], [3.0, 4.0]],
    )
    assert float(query_sigma_map(data, [0.0, 0.0])) == pytest.approx(1.0)
    assert float(query_sigma_map(data, [10.0, 10.0])) == pytest.approx(4.0)
    assert float(query_sigma_map(data, [5.0, 5.0])) == pytest.approx(2.5)
    assert float(query_sigma_map(data, [-20.0, -20.0])) == pytest.approx(1.0)


def test_mc_far_end_exceeds_first_order() -> None:
    """Monte Carlo exceeds the first-order estimate at the far end of a perspective wall."""
    xs = np.array([150.0, 450.0])
    ys = np.array([150.0, 450.0])
    grid_x, grid_y = np.meshgrid(xs, ys, indexing="xy")
    grid_px = np.stack([grid_x, grid_y], axis=-1)
    analytic = analytic_sigma_world(H_PERSPECTIVE, grid_px, sigma_px=0.5)
    monte_carlo = monte_carlo_sigma_world(
        H_PERSPECTIVE, SQUARE, grid_px, sigma_px=0.5, samples=200, seed=0
    )
    assert monte_carlo[0, 1] > analytic[0, 1]


def test_face_uses_hull_penalty_and_map() -> None:
    """FaceCalibration delegates hull tests and sigma-map queries."""
    face = FaceCalibration.from_data(_face(H_FLAT))
    assert float(face.hull_penalty([200.0, 200.0])) == pytest.approx(1.5)
    assert float(face.hull_penalty([600.0, 300.0])) == pytest.approx(4.0)
    assert bool(face.is_extrapolated([600.0, 300.0]))
    assert float(face.sigma_world_from_map([100.0, 100.0])) > 0.0


def test_degenerate_hull_rejected() -> None:
    """Collinear reference points cannot form a hull."""
    with pytest.raises(CalibrationError):
        convex_hull(np.array([[0.0, 0.0], [1.0, 1.0], [2.0, 2.0]]))
