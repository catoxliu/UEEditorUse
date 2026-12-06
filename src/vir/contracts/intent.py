"""Intent event and phase-window contracts."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, model_validator


class Button(StrEnum):
    """Mouse button state carried by an intent event."""

    none = "none"
    left = "left"
    right = "right"
    middle = "middle"


class IntentKind(StrEnum):
    """Kind of input event."""

    move = "move"
    down = "down"
    up = "up"


class Phase(StrEnum):
    """Interaction phase."""

    hover = "hover"
    drag = "drag"
    settle = "settle"


class IntentEvent(BaseModel):
    """A single intent event in viewport uv coordinates."""

    t: float
    x: float
    y: float
    button: Button
    kind: IntentKind
    phase: Phase


class PhaseWindows(BaseModel):
    """Phase boundaries for one interaction, in seconds."""

    hover: tuple[float, float]
    drag: tuple[float, float]
    settle: tuple[float, float]
    press_t: float
    release_t: float

    @model_validator(mode="after")
    def _check_ordering(self) -> PhaseWindows:
        """Enforce the frozen phase ordering chain."""
        if not self.hover[0] <= self.hover[1]:
            raise ValueError("hover window requires t_start <= t_end")
        if not self.drag[0] <= self.drag[1]:
            raise ValueError("drag window requires t_start <= t_end")
        if not self.settle[0] <= self.settle[1]:
            raise ValueError("settle window requires t_start <= t_end")
        if not self.hover[1] <= self.press_t:
            raise ValueError("hover.t_end must be <= press_t")
        if not self.press_t <= self.drag[0]:
            raise ValueError("press_t must be <= drag.t_start")
        if not self.drag[0] < self.drag[1]:
            raise ValueError("drag window requires t_start < t_end")
        if not self.drag[1] <= self.release_t:
            raise ValueError("drag.t_end must be <= release_t")
        if not self.release_t <= self.settle[0]:
            raise ValueError("release_t must be <= settle.t_start")
        return self
