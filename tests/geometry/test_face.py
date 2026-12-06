"""Acceptance tests for FaceCalibration."""

import numpy as np
import pytest

from vir.contracts.calibration import FaceCalibrationData, SigmaMapData
from vir.geometry.face import FaceCalibration

H_TRUE = np.array(
    [
        [100.0, 10.0, 50.0],
        [5.0, 100.0, 40.0],
        [0.02, 0.01, 1.0],
    ],
    dtype=np.float64,
)


def _data(H: np.ndarray = H_TRUE, viewport: tuple[int, int] = (1280, 720)) -> FaceCalibrationData:
    return FaceCalibrationData(
        face_id="wall_front",
        H=H.tolist(),
        viewport_size=viewport,
        reference_points=[],
        condition_number=2.0,
        heldout_residual_px_max=0.5,
        heldout_residual_world_max_m=0.005,
        sigma_p=0.2,
        sigma_H_rel=0.001,
        hull_polygon_px=[(0.0, 0.0), (1000.0, 0.0), (1000.0, 1000.0), (0.0, 1000.0)],
        sigma_map=SigmaMapData(origin_px=(0.0, 0.0), cell_px=(10.0, 10.0), grid=[[0.1]]),
        edges_1d=[],
        validity="full",
        gate_failures=[],
    )


def test_world_px_roundtrip() -> None:
    """World -> px -> world roundtrips within 1e-9 for a perspective H."""
    face = FaceCalibration.from_data(_data())
    rng = np.random.default_rng(0)
    world = rng.uniform([0.0, 0.0], [4.0, 3.0], size=(100, 2))
    np.testing.assert_allclose(face.px_to_world(face.world_to_px(world)), world, atol=1e-9)


def test_local_scale_matches_numeric_jacobian() -> None:
    """Analytic local scale matches a central-difference Jacobian."""
    face = FaceCalibration.from_data(_data())
    point = np.array([1.7, 1.1])
    epsilon = 1e-6
    base = np.array([1.0, 0.0])
    other = np.array([0.0, 1.0])
    dx_du = (
        face.world_to_px(point + epsilon * base) - face.world_to_px(point - epsilon * base)
    ) / (2 * epsilon)
    dx_dv = (
        face.world_to_px(point + epsilon * other) - face.world_to_px(point - epsilon * other)
    ) / (2 * epsilon)
    numeric = np.column_stack([dx_du, dx_dv])
    numeric_scale = np.linalg.svd(numeric, compute_uv=False)[0]
    analytic_scale = float(face.local_scale(point))
    assert analytic_scale == pytest.approx(numeric_scale, rel=1e-4)


def test_scale_varies_with_depth() -> None:
    """A perspective homography makes the near end larger than the far end."""
    H = np.array([[100.0, 0.0, 0.0], [0.0, 100.0, 0.0], [0.05, 0.0, 1.0]])
    face = FaceCalibration.from_data(_data(H=H))
    near = float(face.local_scale([0.0, 1.0]))
    far = float(face.local_scale([4.0, 1.0]))
    assert near > far


def test_sigma_world_inverse_scale() -> None:
    """With s=100 px/m, sigma_world = 1.5 * sigma_px / s."""
    H = np.array([[100.0, 0.0, 0.0], [0.0, 100.0, 0.0], [0.0, 0.0, 1.0]])
    face = FaceCalibration.from_data(_data(H=H))
    sigma = float(face.sigma_world([1.0, 1.0], 0.2))
    assert sigma == pytest.approx(1.5 * 0.2 / 100.0, rel=1e-12)
