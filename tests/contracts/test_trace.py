"""Acceptance tests for the Trace contract."""

import pytest
from pydantic import ValidationError

from vir.contracts.intent import PhaseWindows
from vir.contracts.observation import HandleClass, HandleState, Observation
from vir.contracts.trace import FrameObservations, FrameRef, Trace, TraceMeta


def _meta(**overrides: object) -> TraceMeta:
    payload: dict[str, object] = {
        "schema_version": "1.0",
        "run_id": "0123456789abcdef0123456789abcdef",
        "case_id": "P0_front_normal",
        "created_at": "2026-12-07T10:00:00",
        "viewport_rect": (0, 0, 1280, 720),
        "dpi_scale": 1.0,
        "monitor_origin": (0, 0),
        "color_space": "srgb",
        "render_profile_id": "synthetic-default",
        "intent_clock_domain": "os_monotonic",
        "camera_fingerprint": "0123456789abcdef",
        "platform": "synthetic",
        "sigma_inputs": {},
    }
    payload.update(overrides)
    return TraceMeta.model_validate(payload)


def _phases() -> PhaseWindows:
    return PhaseWindows(
        hover=(0.0, 1.0),
        drag=(1.0, 2.0),
        settle=(2.0, 3.0),
        press_t=1.0,
        release_t=2.0,
    )


def _observation() -> Observation:
    return Observation(
        id="h1",
        uv=(0.5, 0.5),
        confidence=0.9,
        bbox=(0.45, 0.45, 0.55, 0.55),
        handle_class=HandleClass.screen_space,
        state=HandleState.hover,
        appearance="0123456789abcdef",
    )


def _trace(**overrides: object) -> Trace:
    payload: dict[str, object] = {
        "meta": _meta(),
        "frames": [
            FrameRef(t=0.0, index=0, full_path="frames/000000.png"),
            FrameRef(t=0.1, index=1, full_path="frames/000001.png"),
        ],
        "intent": [],
        "observations": [
            FrameObservations(t=0.0, frame_index=0, observations=[_observation()])
        ],
        "phases": _phases(),
        "calibration_id": None,
    }
    payload.update(overrides)
    return Trace.model_validate(payload)


def test_frames_must_increase() -> None:
    """Frame index and time must both strictly increase."""
    with pytest.raises(ValidationError):
        _trace(
            frames=[
                FrameRef(t=0.0, index=0, full_path="a.png"),
                FrameRef(t=0.1, index=0, full_path="b.png"),
            ]
        )
    with pytest.raises(ValidationError):
        _trace(
            frames=[
                FrameRef(t=0.1, index=0, full_path="a.png"),
                FrameRef(t=0.1, index=1, full_path="b.png"),
            ]
        )


def test_orphan_observation_rejected() -> None:
    """Observations must reference an existing frame index."""
    with pytest.raises(ValidationError):
        _trace(
            observations=[
                FrameObservations(t=9.0, frame_index=99, observations=[_observation()])
            ]
        )


def test_clock_domain_required() -> None:
    """intent_clock_domain has no default."""
    payload = _meta().model_dump()
    del payload["intent_clock_domain"]
    with pytest.raises(ValidationError):
        TraceMeta.model_validate(payload)


def test_trace_json_roundtrip() -> None:
    """A minimal valid trace survives a JSON roundtrip."""
    trace = _trace()
    assert Trace.model_validate_json(trace.model_dump_json()) == trace
