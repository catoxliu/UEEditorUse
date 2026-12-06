"""Acceptance tests for intent events and phase windows."""

import pytest
from pydantic import ValidationError

from vir.contracts.intent import (
    Button,
    IntentEvent,
    IntentKind,
    Phase,
    PhaseWindows,
)


def _windows(**overrides: object) -> PhaseWindows:
    payload: dict[str, object] = {
        "hover": (0.0, 1.0),
        "drag": (1.0, 2.0),
        "settle": (2.0, 3.0),
        "press_t": 1.0,
        "release_t": 2.0,
    }
    payload.update(overrides)
    return PhaseWindows.model_validate(payload)


def test_phase_order_rejected() -> None:
    """drag starting before press must be rejected."""
    with pytest.raises(ValidationError):
        _windows(press_t=1.5, drag=(1.0, 2.0))


def test_phase_order_ok() -> None:
    """The canonical ordering is accepted."""
    windows = _windows()
    assert windows.press_t == windows.drag[0]


def test_release_after_settle_rejected() -> None:
    """release after settle starts is rejected."""
    with pytest.raises(ValidationError):
        _windows(release_t=2.5)


def test_intent_event_json_roundtrip() -> None:
    """IntentEvent survives a JSON roundtrip."""
    event = IntentEvent(
        t=1.25,
        x=0.4,
        y=0.6,
        button=Button.left,
        kind=IntentKind.down,
        phase=Phase.drag,
    )
    assert IntentEvent.model_validate_json(event.model_dump_json()) == event
