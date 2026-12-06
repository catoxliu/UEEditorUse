"""Acceptance tests for the Observation contract."""

import pytest
from pydantic import ValidationError

from vir.contracts.observation import HandleClass, HandleState, Observation


def _observation(**overrides: object) -> Observation:
    payload: dict[str, object] = {
        "id": "h1",
        "uv": (0.25, 0.5),
        "confidence": 0.9,
        "bbox": (0.2, 0.45, 0.3, 0.55),
        "class": HandleClass.world_space,
        "state": HandleState.hover,
        "appearance": "0123456789abcdef",
    }
    payload.update(overrides)
    return Observation.model_validate(payload)


def test_missing_requires_none_fields() -> None:
    """state=missing with a non-None uv must be rejected."""
    with pytest.raises(ValidationError):
        _observation(state=HandleState.missing, uv=(0.1, 0.2))


def test_non_missing_requires_uv() -> None:
    """A non-missing state requires uv."""
    with pytest.raises(ValidationError):
        _observation(state=HandleState.default, uv=None)


def test_non_missing_requires_bbox() -> None:
    """A non-missing state requires bbox."""
    with pytest.raises(ValidationError):
        _observation(state=HandleState.default, bbox=None)


def test_alias_roundtrip() -> None:
    """The ``class`` alias survives a JSON roundtrip."""
    observation = _observation()
    dumped = observation.model_dump_json(by_alias=True)
    assert '"class"' in dumped
    assert Observation.model_validate_json(dumped) == observation


def test_uv_range() -> None:
    """uv coordinates outside [0, 1]^2 are rejected."""
    with pytest.raises(ValidationError):
        _observation(uv=(1.2, 0.5))


def test_bbox_order() -> None:
    """bbox requires x0 < x1 and y0 < y1."""
    with pytest.raises(ValidationError):
        _observation(bbox=(0.5, 0.4, 0.4, 0.6))
    with pytest.raises(ValidationError):
        _observation(bbox=(0.2, 0.6, 0.3, 0.5))


def test_missing_all_none_is_valid() -> None:
    """A fully explicit missing observation is valid."""
    observation = _observation(
        state=HandleState.missing,
        uv=None,
        bbox=None,
        appearance=None,
        confidence=0.0,
    )
    assert observation.state is HandleState.missing
