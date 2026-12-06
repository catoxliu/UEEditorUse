"""Acceptance tests for the calibration contracts."""

import pytest
from pydantic import ValidationError

from vir.contracts.calibration import (
    CalibrationBundle,
    Edge1DData,
    FaceCalibrationData,
    ReferencePoint,
    SigmaMapData,
)


def _face(**overrides: object) -> FaceCalibrationData:
    payload: dict[str, object] = {
        "face_id": "wall_front",
        "H": [[100.0, 0.0, 100.0], [0.0, 100.0, 100.0], [0.0, 0.0, 1.0]],
        "viewport_size": (1280, 720),
        "reference_points": [
            ReferencePoint(
                label="corner_bl",
                world_uv=(0.0, 0.0),
                px=(100.0, 600.0),
                role="solve",
            )
        ],
        "condition_number": 1.5,
        "heldout_residual_px_max": 0.4,
        "heldout_residual_world_max_m": 0.004,
        "sigma_p": 0.2,
        "sigma_H_rel": 0.001,
        "hull_polygon_px": [(100.0, 100.0), (900.0, 100.0), (900.0, 600.0)],
        "sigma_map": SigmaMapData(
            origin_px=(100.0, 100.0),
            cell_px=(25.0, 15.0),
            grid=[[0.1, 0.2], [0.3, 0.4]],
        ),
        "edges_1d": [
            Edge1DData(
                edge_id="bottom",
                a_world=(0.0, 0.0),
                b_world=(4.0, 0.0),
                abc=(1.0, 0.0, 0.0),
            )
        ],
        "validity": "full",
        "gate_failures": [],
    }
    payload.update(overrides)
    return FaceCalibrationData.model_validate(payload)


def test_h_shape_and_h33() -> None:
    """H must be 3x3 with h33 approximately 1."""
    with pytest.raises(ValidationError):
        _face(H=[[1.0, 0.0], [0.0, 1.0]])
    with pytest.raises(ValidationError):
        _face(H=[[100.0, 0.0, 100.0], [0.0, 100.0, 100.0], [0.0, 0.0, 2.0]])
    assert _face().H[2][2] == 1.0


def test_validity_enum() -> None:
    """Only full, pixel_only and invalid are accepted."""
    with pytest.raises(ValidationError):
        _face(validity="excellent")


def test_bundle_roundtrip() -> None:
    """A calibration bundle survives a JSON roundtrip."""
    bundle = CalibrationBundle(
        faces=[_face()],
        camera_fingerprint="0123456789abcdef",
        reference_frame_path="calibration/reference.png",
        calibration_timestamp="2026-12-07T10:00:00",
        hardware_fingerprint="fedcba9876543210",
    )
    assert CalibrationBundle.model_validate_json(bundle.model_dump_json()) == bundle
