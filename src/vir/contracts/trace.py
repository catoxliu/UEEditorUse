"""Trace contract: frames, intent, observations, phase windows and metadata."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, model_validator

from vir.contracts.intent import IntentEvent, PhaseWindows
from vir.contracts.observation import Observation
from vir.contracts.results import DegradationRecord


class FrameRef(BaseModel):
    """Reference to one stored frame."""

    t: float
    index: int
    full_path: str
    roi_path: str | None = None


class FrameObservations(BaseModel):
    """All observations extracted from one frame."""

    t: float
    frame_index: int
    observations: list[Observation]


class TraceMeta(BaseModel):
    """Run-level metadata required to interpret a trace."""

    schema_version: str
    run_id: str
    case_id: str
    created_at: str
    viewport_rect: tuple[int, int, int, int]
    dpi_scale: float
    monitor_origin: tuple[int, int]
    color_space: Literal["srgb", "hdr", "linear"]
    render_profile_id: str
    intent_clock_domain: Literal["os_monotonic", "engine_tick", "device_monotonic"]
    frame_clock_domain: Literal["os_monotonic"] = "os_monotonic"
    camera_fingerprint: str
    platform: str
    sigma_inputs: dict


class Trace(BaseModel):
    """A complete, replayable interaction trace."""

    meta: TraceMeta
    frames: list[FrameRef]
    intent: list[IntentEvent]
    observations: list[FrameObservations]
    phases: PhaseWindows
    calibration_id: str | None
    degradations: list[DegradationRecord] = []

    @model_validator(mode="after")
    def _check_frame_consistency(self) -> Trace:
        """Enforce strictly increasing frames and non-orphan observations."""
        for previous, current in zip(self.frames, self.frames[1:], strict=False):
            if current.index <= previous.index:
                raise ValueError("frames.index must be strictly increasing")
            if current.t <= previous.t:
                raise ValueError("frames.t must be strictly increasing")

        frame_indices = {frame.index for frame in self.frames}
        for frame_observation in self.observations:
            if frame_observation.frame_index not in frame_indices:
                raise ValueError(
                    "observations.frame_index must reference an existing frame: "
                    f"{frame_observation.frame_index}"
                )
        return self
