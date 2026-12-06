"""Perception detectors, trackers and identity assignment."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Detection:
    """One detected handle in viewport pixels."""

    uv_px: tuple[float, float]
    bbox_px: tuple[float, float, float, float]
    confidence: float
    appearance: str | None = None
