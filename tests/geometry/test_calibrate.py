"""Acceptance tests for the calibration pipeline."""

import numpy as np
import pytest

from vir.contracts.project import WorldReference
from vir.contracts.trace import TraceMeta
from vir.errors import CalibrationError
from vir.geometry.calibrate import build_calibration, check_viewport
from vir.geometry.homography import apply_h

H_TRUE = np.array(
    [[120.0, 20.0, 100.0], [10.0, 110.0, 50.0], [0.01, 0.005, 1.0]],
    dtype=np.float64,
)
VIEWPORT = (1280, 720)
SURFACE = "outer wall surface, thickness excluded"


def _world(points: list[dict], edges: list[dict] | None = None) -> WorldReference:
    return WorldReference(
        face_id="wall_front",
        plane_frame={"origin": [0, 0, 0], "basis_u": [1, 0, 0], "basis_v": [0, 1, 0]},
        reference_points=points,
        known_lengths=[{"label": "bottom", "a": [0.0, 0.0], "b": [4.0, 0.0], "length_m": 4.0}],
        edge_definitions=edges
        or [
            {
                "edge_id": "bottom",
                "a": [0.0, 0.0],
                "b": [4.0, 0.0],
                "mid": [2.0, 0.0],
            }
        ],
        surface_note=SURFACE,
    )


def _points() -> list[dict]:
    return [
        {"label": "c0", "world_uv": [0.0, 0.0], "role": "solve"},
        {"label": "c1", "world_uv": [4.0, 0.0], "role": "solve"},
        {"label": "c2", "world_uv": [4.0, 3.0], "role": "solve"},
        {"label": "c3", "world_uv": [0.0, 3.0], "role": "solve"},
        {"label": "h0", "world_uv": [1.0, 1.0], "role": "holdout"},
        {"label": "h1", "world_uv": [2.0, 1.5], "role": "holdout"},
        {"label": "h2", "world_uv": [3.0, 2.0], "role": "holdout"},
    ]


def _locator(noise_px: float = 0.2, seed: int = 0, bad_label: str | None = None):
    rng = np.random.default_rng(seed)

    def locate(image: np.ndarray, hint: dict) -> tuple[float, float]:
        point = apply_h(H_TRUE, np.asarray(hint["world_uv"], dtype=np.float64))
        point = point + rng.normal(0.0, noise_px, size=2)
        if bad_label is not None and hint["label"] == bad_label:
            point = point + np.array([5.0, 0.0])
        return float(point[0]), float(point[1])

    return locate


def _meta(viewport: tuple[int, int] = VIEWPORT) -> TraceMeta:
    return TraceMeta(
        schema_version="1.0",
        run_id="0123456789abcdef0123456789abcdef",
        case_id="P0",
        created_at="2026-12-07T10:00:00",
        viewport_rect=(0, 0, viewport[0], viewport[1]),
        dpi_scale=1.0,
        monitor_origin=(0, 0),
        color_space="srgb",
        render_profile_id="synthetic-default",
        intent_clock_domain="os_monotonic",
        camera_fingerprint="0123456789abcdef",
        platform="synthetic",
        sigma_inputs={},
    )


def test_full_calibration_validity_full() -> None:
    """Four solve and three holdout points with 0.2 px noise yield validity full."""
    image = np.zeros((720, 1280, 3), dtype=np.uint8)
    data = build_calibration(_world(_points()), image, _locator(), VIEWPORT, sigma_p=0.2)
    assert data.validity == "full"
    assert data.gate_failures == []
    assert data.heldout_residual_px_max is not None
    assert data.heldout_residual_px_max < 1.0
    assert len(data.edges_1d) == 1
    assert len(data.sigma_map.grid) == 32


def test_bad_holdout_degrades_pixel_only() -> None:
    """A holdout error of 5 px fails the pixel gate and degrades to pixel_only."""
    image = np.zeros((720, 1280, 3), dtype=np.uint8)
    data = build_calibration(
        _world(_points()), image, _locator(bad_label="h1"), VIEWPORT, sigma_p=0.2
    )
    assert data.validity == "pixel_only"
    assert "holdout_px" in data.gate_failures
    assert data.heldout_residual_px_max is not None
    assert data.heldout_residual_px_max >= 1.0


def test_only_1d_path() -> None:
    """Three reference points fall back to the 1D edge path."""
    points = [
        {"label": "a", "world_uv": [0.0, 0.0], "role": "solve"},
        {"label": "b", "world_uv": [4.0, 0.0], "role": "solve"},
        {"label": "c", "world_uv": [2.0, 2.0], "role": "solve"},
    ]
    image = np.zeros((720, 1280, 3), dtype=np.uint8)
    data = build_calibration(_world(points), image, _locator(), VIEWPORT)
    assert data.validity == "pixel_only"
    assert "only_1d" in data.gate_failures
    assert len(data.edges_1d) == 1


def test_viewport_mismatch_record() -> None:
    """A viewport mismatch is reported explicitly, not raised silently."""
    image = np.zeros((720, 1280, 3), dtype=np.uint8)
    data = build_calibration(_world(_points()), image, _locator(), VIEWPORT)
    assert check_viewport(data, _meta()) is None
    record = check_viewport(data, _meta((1920, 1080)))
    assert record is not None
    assert record.code == "calibration_viewport_mismatch"


def test_calibration_rejects_too_few_points() -> None:
    """Fewer than three reference points cannot calibrate."""
    image = np.zeros((720, 1280, 3), dtype=np.uint8)
    points = [{"label": "a", "world_uv": [0.0, 0.0], "role": "solve"}] * 2
    with pytest.raises(CalibrationError, match="at least 3"):
        build_calibration(_world(points), image, _locator(), VIEWPORT)
