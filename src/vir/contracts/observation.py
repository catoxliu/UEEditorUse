"""Observation contract for a single handle in a single frame."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class HandleClass(StrEnum):
    """How a handle's screen size is defined."""

    screen_space = "screen_space"
    world_space = "world_space"


class HandleState(StrEnum):
    """Interaction state of a handle; ``missing`` is an explicit state."""

    default = "default"
    hover = "hover"
    active = "active"
    disabled = "disabled"
    missing = "missing"


class Observation(BaseModel):
    """A per-frame observation of one handle, expressed in viewport uv coordinates."""

    model_config = ConfigDict(populate_by_name=True)

    id: str
    uv: tuple[float, float] | None
    confidence: float = Field(ge=0.0, le=1.0)
    bbox: tuple[float, float, float, float] | None
    handle_class: HandleClass = Field(alias="class")
    state: HandleState
    appearance: str | None = None

    @model_validator(mode="after")
    def _check_presence_and_ranges(self) -> Observation:
        """Enforce missing/found consistency and geometric ranges."""
        fields_are_none = self.uv is None and self.bbox is None and self.appearance is None
        if self.state is HandleState.missing:
            if not fields_are_none:
                raise ValueError(
                    "state=missing requires uv, bbox and appearance to all be None"
                )
            return self

        if self.uv is None:
            raise ValueError("non-missing observation requires uv")
        if self.bbox is None:
            raise ValueError("non-missing observation requires bbox")

        for coord in self.uv:
            if not 0.0 <= coord <= 1.0:
                raise ValueError(f"uv must lie in [0, 1]^2, got {self.uv}")

        x0, y0, x1, y1 = self.bbox
        if not x0 < x1:
            raise ValueError(f"bbox requires x0 < x1, got {self.bbox}")
        if not y0 < y1:
            raise ValueError(f"bbox requires y0 < y1, got {self.bbox}")
        return self
