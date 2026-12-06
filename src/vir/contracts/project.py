"""Project data contracts (S3 world reference, S4 handle spec, S5 appearance)."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from vir.contracts.observation import HandleClass, HandleState


class WorldReference(BaseModel):
    """S3 world reference data for one face."""

    face_id: str
    plane_frame: dict
    reference_points: list[dict]
    known_lengths: list[dict]
    edge_definitions: list[dict]
    unit: Literal["m"] = "m"
    surface_note: str = Field(min_length=1)


class HandleSpec(BaseModel):
    """S4 semantic spec for one handle."""

    handle_id: str
    face_id: str
    handle_class: HandleClass
    drag_axis_world: tuple[float, float]
    limit_min_m: float | None
    limit_max_m: float | None
    delta_spec_m: float | None
    delta_spec_px: float = 3.0
    snap_step_m: float | None
    expected_screen_size_m: float | None
    label: str
    priority: Literal["P0", "P1", "P2", "P3"]

    @model_validator(mode="after")
    def _check_unit_axis(self) -> HandleSpec:
        """The drag axis must be a unit vector in the face-local frame."""
        norm = math.hypot(*self.drag_axis_world)
        if abs(norm - 1.0) > 1e-6:
            raise ValueError(f"drag_axis_world must be a unit vector, got norm {norm}")
        return self


class AppearanceKey(BaseModel):
    """S5 appearance key for one handle state."""

    handle_id: str
    state: HandleState
    key_type: Literal["color", "template", "learned"]
    color_hsv_min: tuple[int, int, int] | None = None
    color_hsv_max: tuple[int, int, int] | None = None
    template_ref: str | None = None
    template_scales: list[float] = Field(default_factory=lambda: [0.75, 1.0, 1.25])
    learned_model_ref: str | None = None
    absent_expected_in: list[HandleState] = Field(default_factory=list)

    @model_validator(mode="after")
    def _reject_missing_state(self) -> AppearanceKey:
        """Appearance keys describe present states only."""
        if self.state is HandleState.missing:
            raise ValueError("appearance keys must not target state=missing")
        return self


class ProjectSpec(BaseModel):
    """Complete project data: world faces, handles and appearance keys."""

    project_id: str
    world: list[WorldReference]
    handles: list[HandleSpec]
    appearance: list[AppearanceKey]
