"""Calibration bundle contracts (face homography, error map, 1D edges)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, model_validator


class ReferencePoint(BaseModel):
    """A calibration reference point in world-local and viewport pixel space."""

    label: str
    world_uv: tuple[float, float]
    px: tuple[float, float]
    role: Literal["solve", "holdout"]
    residual_px: float | None = None
    residual_world_m: float | None = None


class SigmaMapData(BaseModel):
    """A regular error map grid in viewport pixel space."""

    origin_px: tuple[float, float]
    cell_px: tuple[float, float]
    grid: list[list[float]]


class Edge1DData(BaseModel):
    """A 1D projective transform along one face edge."""

    edge_id: str
    a_world: tuple[float, float]
    b_world: tuple[float, float]
    abc: tuple[float, float, float]


class FaceCalibrationData(BaseModel):
    """Calibration data for one planar face."""

    face_id: str
    H: list[list[float]]
    viewport_size: tuple[int, int]
    reference_points: list[ReferencePoint]
    condition_number: float
    heldout_residual_px_max: float | None
    heldout_residual_world_max_m: float | None
    sigma_p: float
    sigma_H_rel: float
    hull_polygon_px: list[tuple[float, float]]
    sigma_map: SigmaMapData
    edges_1d: list[Edge1DData]
    validity: Literal["full", "pixel_only", "invalid"]
    gate_failures: list[str]

    @model_validator(mode="after")
    def _check_homography(self) -> FaceCalibrationData:
        """Require a 3x3 homography normalized so h33 is 1."""
        if len(self.H) != 3 or any(len(row) != 3 for row in self.H):
            raise ValueError("H must be a 3x3 matrix")
        h33 = self.H[2][2]
        if abs(h33 - 1.0) > 1e-6:
            raise ValueError(f"H must be normalized with h33 == 1, got {h33}")
        return self


class CalibrationBundle(BaseModel):
    """All calibration faces plus provenance for one run."""

    faces: list[FaceCalibrationData]
    camera_fingerprint: str
    reference_frame_path: str
    calibration_timestamp: str
    hardware_fingerprint: str
