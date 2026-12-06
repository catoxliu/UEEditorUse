"""Static noise-floor calibration (ADR-3)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from vir.errors import VirError
from vir.perception import Detection

MIN_FRAMES = 60
MAD_SCALE = 1.4826
SIGNIFICANCE_SIGMA = 3.0
MIN_GRAY_DELTA = 8.0

Detector = Callable[[np.ndarray], list[Detection]]


@dataclass(frozen=True)
class NoiseFloor:
    """Static noise statistics used by A12 and sigma calibration."""

    mad_map: np.ndarray
    p0: float
    sigma_rnd_px: float
    n_frames: int


def _gray(image: np.ndarray) -> np.ndarray:
    array = np.asarray(image, dtype=np.float64)
    if array.ndim == 3:
        return array.mean(axis=2)
    return array


def _detect_centroid(detector: Detector, frame: np.ndarray) -> tuple[float, float] | None:
    detections = detector(frame)
    if not detections:
        return None
    return detections[0].uv_px


def noise_floor(frames: list[np.ndarray], detector: Detector | None = None) -> NoiseFloor:
    """Calibrate pixel MAD, baseline change rate and detector jitter from static frames."""
    if len(frames) < MIN_FRAMES:
        raise VirError(f"noise calibration needs at least {MIN_FRAMES} frames, got {len(frames)}")
    stack = np.stack([_gray(frame) for frame in frames])
    median = np.median(stack, axis=0)
    mad_map = np.median(np.abs(stack - median), axis=0)
    threshold = np.maximum(SIGNIFICANCE_SIGMA * MAD_SCALE * mad_map, MIN_GRAY_DELTA)
    changed = np.abs(stack - median) > threshold
    p0 = float(np.mean(changed))

    sigma_rnd = 0.0
    if detector is not None:
        points = [point for frame in frames if (point := _detect_centroid(detector, frame))]
        if len(points) >= 2:
            array = np.asarray(points, dtype=np.float64)
            sigma_rnd = float(np.max(array.std(axis=0, ddof=0)))
    return NoiseFloor(
        mad_map=mad_map,
        p0=p0,
        sigma_rnd_px=sigma_rnd,
        n_frames=len(frames),
    )
