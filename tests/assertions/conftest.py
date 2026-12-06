"""Shared fixtures for predicate tests."""

from __future__ import annotations

import pytest

from vir.assertions import PredicateContext
from vir.contracts.observation import HandleClass, HandleState
from vir.contracts.project import HandleSpec
from vir.testing.synthetic import TARGET_HANDLE_ID, make_calibration
from vir.tolerance.derive import ToleranceContext, derive_tolerances
from vir.tolerance.sigma import SigmaInputs


@pytest.fixture
def spec() -> HandleSpec:
    return HandleSpec(
        handle_id=TARGET_HANDLE_ID,
        face_id="wall_front",
        handle_class=HandleClass.world_space,
        drag_axis_world=(1.0, 0.0),
        limit_min_m=0.5,
        limit_max_m=3.5,
        delta_spec_m=4.0,
        delta_spec_px=3.0,
        snap_step_m=None,
        expected_screen_size_m=0.4,
        label="wall handle",
        priority="P0",
    )


@pytest.fixture
def ctx() -> PredicateContext:
    return PredicateContext(viewport_size=(1280, 720), sigma_inputs=SigmaInputs())


@pytest.fixture
def calib():
    return make_calibration((1280, 720), 100.0, perspective=False).faces[0]


def tolerance_rows(spec: HandleSpec, calib, ctx: PredicateContext):
    return derive_tolerances(
        spec,
        calib,
        ctx.sigma_inputs,
        ToleranceContext(
            handle_uv_px=(400.0, 360.0),
            viewport_size=ctx.viewport_size,
            other_handle_count=3,
            drag_frame_count=120,
            hover_baseline_p0=0.0,
            travel_px=400.0,
            mean_speed_px_s=200.0,
        ),
    )


def pin_target(trace, state=HandleState.hover):
    """Freeze the target at its press position and optionally force a state."""
    pinned = trace.model_copy(deep=True)
    width, height = pinned.meta.viewport_rect[2:]
    press_t = pinned.phases.press_t
    release_t = pinned.phases.release_t
    start_uv = None
    for frame in pinned.observations:
        if frame.t >= press_t:
            for observation in frame.observations:
                if observation.id == TARGET_HANDLE_ID and observation.uv is not None:
                    start_uv = observation.uv
                    break
        if start_uv is not None:
            break
    assert start_uv is not None
    for frame in pinned.observations:
        if not (press_t <= frame.t <= release_t):
            continue
        for observation in frame.observations:
            if observation.id != TARGET_HANDLE_ID:
                continue
            observation.uv = start_uv
            x0, y0, x1, y1 = observation.bbox
            width_norm = x1 - x0
            height_norm = y1 - y0
            observation.bbox = (
                start_uv[0] - width_norm / 2,
                start_uv[1] - height_norm / 2,
                start_uv[0] + width_norm / 2,
                start_uv[1] + height_norm / 2,
            )
            observation.state = state
    assert width > 0 and height > 0
    return pinned


def force_state(trace, state: HandleState):
    """Force the target state on all drag-phase observations."""
    result = trace.model_copy(deep=True)
    start, end = result.phases.drag
    for frame in result.observations:
        if start <= frame.t <= end:
            for observation in frame.observations:
                if observation.id == TARGET_HANDLE_ID:
                    observation.state = state
    return result
