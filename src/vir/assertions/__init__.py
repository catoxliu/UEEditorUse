"""Pure-function predicates A1-A13 and the evaluation engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from vir.contracts.observation import HandleState, Observation
from vir.contracts.trace import FrameObservations, Trace
from vir.tolerance.sigma import SigmaInputs


@dataclass
class PredicateContext:
    """Runtime context available to every predicate (pure data, no ports)."""

    viewport_size: tuple[int, int]
    sigma_inputs: SigmaInputs
    noise_floor: Any = None
    baseline_crops: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if self.baseline_crops is None:
            self.baseline_crops = {}


def phase_frames(
    trace: Trace, phase: str
) -> list[FrameObservations]:
    """Return frame observations whose time lies inside a phase window."""
    start, end = getattr(trace.phases, phase)
    return [frame for frame in trace.observations if start <= frame.t <= end]


def target_observations(
    trace: Trace, handle_id: str, phase: str | None = None
) -> list[tuple[float, Observation | None]]:
    """Return (time, observation-or-None) for one handle, optionally in a phase."""
    frames = trace.observations if phase is None else phase_frames(trace, phase)
    result: list[tuple[float, Observation | None]] = []
    for frame in frames:
        match = next(
            (observation for observation in frame.observations if observation.id == handle_id),
            None,
        )
        result.append((frame.t, match))
    return result


def observation_px(
    observation: Observation, viewport_size: tuple[int, int]
) -> NDArray[np.float64] | None:
    """Convert an observation's uv to viewport pixels."""
    if observation.uv is None:
        return None
    width, height = viewport_size
    return np.array(
        [observation.uv[0] * width, observation.uv[1] * height],
        dtype=np.float64,
    )


def active_baseline_available(ctx: PredicateContext) -> bool:
    """Whether active-state appearance keys exist (empty context means not needed)."""
    if not ctx.baseline_crops:
        return True
    return HandleState.active in ctx.baseline_crops or "active" in ctx.baseline_crops
