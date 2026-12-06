"""Acceptance tests for project data contracts."""

import pytest
from pydantic import ValidationError

from vir.contracts.observation import HandleClass, HandleState
from vir.contracts.project import AppearanceKey, HandleSpec, WorldReference


def _world(**overrides: object) -> WorldReference:
    payload: dict[str, object] = {
        "face_id": "wall_front",
        "plane_frame": {"origin": [0, 0, 0], "basis_u": [1, 0, 0]},
        "reference_points": [],
        "known_lengths": [],
        "edge_definitions": [],
        "surface_note": "outer surface, thickness excluded",
    }
    payload.update(overrides)
    return WorldReference.model_validate(payload)


def _handle(**overrides: object) -> HandleSpec:
    payload: dict[str, object] = {
        "handle_id": "h1",
        "face_id": "wall_front",
        "handle_class": HandleClass.world_space,
        "drag_axis_world": (1.0, 0.0),
        "limit_min_m": 0.5,
        "limit_max_m": 3.5,
        "delta_spec_m": 4.0,
        "delta_spec_px": 3.0,
        "snap_step_m": None,
        "expected_screen_size_m": 0.4,
        "label": "wall handle",
        "priority": "P0",
    }
    payload.update(overrides)
    return HandleSpec.model_validate(payload)


def test_unit_cm_rejected() -> None:
    """Unit cm must be rejected; only metres are accepted."""
    with pytest.raises(ValidationError):
        _world(unit="cm")


def test_surface_note_required() -> None:
    """An empty surface note is rejected."""
    with pytest.raises(ValidationError):
        _world(surface_note="")


def test_axis_must_be_unit() -> None:
    """A non-unit drag axis is rejected."""
    with pytest.raises(ValidationError):
        _handle(drag_axis_world=(1.0, 1.0))
    assert _handle(drag_axis_world=(0.0, -1.0)).drag_axis_world == (0.0, -1.0)


def test_appearance_rejects_missing_state() -> None:
    """Appearance keys may not target the explicit missing state."""
    with pytest.raises(ValidationError):
        AppearanceKey(
            handle_id="h1",
            state=HandleState.missing,
            key_type="color",
        )
