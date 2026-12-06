"""Acceptance tests for the synthetic wall logic (no display)."""

import numpy as np

from tools.synthetic_app.main import H_TRUE, LIMITS_M, WallModel
from vir.geometry.homography import apply_h


def _model(**defects) -> WallModel:
    return WallModel(**defects)


def test_wall_model_drag_1to1() -> None:
    """Dragging one metre moves the handle one metre in world space."""
    model = _model()
    handle = model.handle_pixel("h_world_left")
    assert model.press(handle) == "h_world_left"
    target = apply_h(H_TRUE, np.array([2.0, 0.5]))
    model.move(tuple(target))
    np.testing.assert_allclose(model.world["h_world_left"][0], 2.0, atol=0.01)


def test_limits_clamp() -> None:
    """World position clamps to the declared limits."""
    model = _model()
    model.press(model.handle_pixel("h_world_right"))
    model.move((5000.0, 500.0))
    assert model.world["h_world_right"][0] <= LIMITS_M[1]
    np.testing.assert_allclose(model.world["h_world_right"][0], LIMITS_M[1], atol=1e-9)


def test_defect_scale_applied() -> None:
    """The scale defect scales the response by the requested factor."""
    model = _model(defect_scale=0.95)
    model.press(model.handle_pixel("h_world_left"))
    model.move(tuple(apply_h(H_TRUE, np.array([2.0, 0.5]))))
    np.testing.assert_allclose(model.world["h_world_left"][0], 1.95, atol=0.02)


def test_hit_radius() -> None:
    """Only clicks within 12 px hit a handle."""
    model = _model()
    center = model.handle_pixel("h_world_left")
    assert model.hit_test(tuple(center)) == "h_world_left"
    assert model.hit_test((center[0] + 20, center[1])) is None


def test_truth_export_schema() -> None:
    """Truth export contains H, viewport, wall size and handle entries."""
    truth = _model().export_truth()
    assert truth["version"] == "1.0"
    assert np.asarray(truth["H_true"]).shape == (3, 3)
    assert len(truth["handles"]) == 4
    assert {"world", "class", "state", "pixel"} <= set(next(iter(truth["handles"].values())))
