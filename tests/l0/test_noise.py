"""Acceptance tests for noise-floor calibration."""

import numpy as np
import pytest

from vir.errors import VirError
from vir.l0.noise import noise_floor
from vir.perception import Detection


def _static_frames(count: int = 60) -> list[np.ndarray]:
    rng = np.random.default_rng(0)
    base = rng.integers(0, 256, size=(80, 80, 3), dtype=np.uint8)
    return [base.copy() for _ in range(count)]


def _jitter_detector(jitter: float):
    rng = np.random.default_rng(0)

    def detect(frame: np.ndarray) -> list[Detection]:
        point = (40.0 + rng.normal(0.0, jitter), 40.0 + rng.normal(0.0, jitter))
        return [Detection(uv_px=point, bbox_px=(35, 35, 45, 45), confidence=1.0)]

    return detect


def test_static_clean_frames_low_noise() -> None:
    """Clean static frames have a near-zero significant-change baseline."""
    floor = noise_floor(_static_frames())
    assert floor.p0 < 0.001
    assert floor.mad_map.shape == (80, 80)
    assert floor.n_frames == 60


def test_sigma_rnd_from_detector_jitter() -> None:
    """Detector centroid jitter is recovered as sigma_rnd_px."""
    floor = noise_floor(_static_frames(), detector=_jitter_detector(0.5))
    assert floor.sigma_rnd_px == pytest.approx(0.5, abs=0.15)


def test_insufficient_frames_raises() -> None:
    """Fewer than 60 frames is a hard error."""
    with pytest.raises(VirError, match="at least 60"):
        noise_floor(_static_frames(59))
