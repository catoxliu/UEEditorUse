"""Acceptance tests for the tolerance derivation engine."""

import pytest

from vir.contracts.calibration import FaceCalibrationData, SigmaMapData
from vir.contracts.observation import HandleClass
from vir.contracts.project import HandleSpec
from vir.geometry.face import FaceCalibration
from vir.tolerance.derive import (
    ToleranceContext,
    ceil_to_half_px,
    derive_tolerances,
)
from vir.tolerance.sigma import SigmaInputs


def _spec(delta_spec_px: float = 3.0, delta_spec_m: float | None = 4.0) -> HandleSpec:
    return HandleSpec(
        handle_id="h1",
        face_id="wall_front",
        handle_class=HandleClass.world_space,
        drag_axis_world=(1.0, 0.0),
        limit_min_m=0.5,
        limit_max_m=3.5,
        delta_spec_m=delta_spec_m,
        delta_spec_px=delta_spec_px,
        snap_step_m=None,
        expected_screen_size_m=0.4,
        label="wall handle",
        priority="P0",
    )


def _ctx(**overrides: object) -> ToleranceContext:
    payload: dict[str, object] = {
        "handle_uv_px": (100.0, 100.0),
        "viewport_size": (1280, 720),
        "other_handle_count": 3,
        "drag_frame_count": 120,
        "hover_baseline_p0": 0.0,
        "travel_px": 400.0,
        "mean_speed_px_s": 200.0,
    }
    payload.update(overrides)
    return ToleranceContext.model_validate(payload)


def _calib(scale: float) -> FaceCalibration:
    H = [[scale, 0.0, 0.0], [0.0, scale, 0.0], [0.0, 0.0, 1.0]]
    data = FaceCalibrationData(
        face_id="wall_front",
        H=H,
        viewport_size=(1280, 720),
        reference_points=[],
        condition_number=2.0,
        heldout_residual_px_max=0.2,
        heldout_residual_world_max_m=0.002,
        sigma_p=0.2,
        sigma_H_rel=0.001,
        hull_polygon_px=[(0.0, 0.0), (1000.0, 0.0), (1000.0, 1000.0), (0.0, 1000.0)],
        sigma_map=SigmaMapData(origin_px=(0.0, 0.0), cell_px=(1.0, 1.0), grid=[[0.1]]),
        edges_1d=[],
        validity="full",
        gate_failures=[],
    )
    return FaceCalibration.from_data(data)


def test_ceil_to_half_px() -> None:
    """Pixel thresholds round up to the 0.5 px grid."""
    assert ceil_to_half_px(4.15) == 4.5
    assert ceil_to_half_px(3.90) == 4.0
    assert ceil_to_half_px(5.51) == 6.0
    assert ceil_to_half_px(5.87) == 6.0


def test_reference_values_default_sigma() -> None:
    """The default sigma model reproduces the SPEC reference tau values."""
    rows = derive_tolerances(_spec(), _calib(100.0), SigmaInputs(), _ctx())
    assert rows["A1"].tau == pytest.approx(4.5, abs=1e-12)
    assert rows["A2"].tau == pytest.approx(4.0, abs=1e-12)
    assert rows["A3"].tau["p50"] == pytest.approx(2.0, abs=1e-12)
    assert rows["A3"].tau["p95"] == pytest.approx(4.0, abs=1e-12)
    assert rows["A3"].tau["max"] == pytest.approx(8.0, abs=1e-12)
    assert rows["A6"].tau == pytest.approx(6.0, abs=1e-12)
    assert rows["A7"].tau == pytest.approx(6.0, abs=1e-12)
    assert rows["A13"].tau["disp"] == pytest.approx(6.0, abs=1e-12)


def test_a3_excludes_quantization() -> None:
    """A3 uses static sigma, so it is smaller than A1."""
    rows = derive_tolerances(_spec(), _calib(100.0), SigmaInputs(), _ctx())
    assert rows["A3"].sigma_value < rows["A1"].sigma_value


def test_mdr_and_feasible_flip() -> None:
    """Feasibility is delta_spec_px versus the derived MDR."""
    low = derive_tolerances(_spec(delta_spec_px=3.0), _calib(100.0), SigmaInputs(), _ctx())
    high = derive_tolerances(_spec(delta_spec_px=8.0), _calib(100.0), SigmaInputs(), _ctx())
    assert not low["A1"].feasible
    assert high["A1"].feasible
    assert low["A1"].mdr > 3.0


def test_world_rows_scale_with_s() -> None:
    """A8 tau scales inversely with local px/m scale."""
    near = derive_tolerances(_spec(), _calib(100.0), SigmaInputs(), _ctx())
    far = derive_tolerances(_spec(), _calib(10.0), SigmaInputs(), _ctx())
    assert far["A8"].tau / near["A8"].tau == pytest.approx(10.0, rel=1e-9)


def test_sigma_change_propagates() -> None:
    """Doubling random sigma increases every pixel-domain tau."""
    base = derive_tolerances(_spec(), _calib(100.0), SigmaInputs(), _ctx())
    noisy = derive_tolerances(
        _spec(), _calib(100.0), SigmaInputs(sigma_rnd=1.0), _ctx()
    )
    for predicate in ("A1", "A2", "A4", "A5", "A6", "A7"):
        assert noisy[predicate].tau > base[predicate].tau
    for key in ("p50", "p95", "max"):
        assert noisy["A3"].tau[key] > base["A3"].tau[key]
    assert noisy["A13"].tau["disp"] > base["A13"].tau["disp"]


def test_geometry_unavailable_marks_world_rows() -> None:
    """Without calibration, world rows are infeasible with a note."""
    rows = derive_tolerances(_spec(), None, SigmaInputs(), _ctx())
    for predicate in ("A8", "A9", "A10"):
        assert not rows[predicate].feasible
        assert "geometry_unavailable" in rows[predicate].notes


def test_a11_notes_minimum_observed_size() -> None:
    """A11 always records the 30 px minimum-size requirement."""
    rows = derive_tolerances(_spec(), _calib(100.0), SigmaInputs(), _ctx())
    assert "requires_L_ge_30px" in rows["A11"].notes
    assert rows["A11"].feasible  # expected 0.4 m * 100 px/m = 40 px
