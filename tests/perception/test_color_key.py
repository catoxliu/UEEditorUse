"""Acceptance tests for the color-key detector."""

import numpy as np

from vir.contracts.observation import HandleState
from vir.contracts.project import AppearanceKey
from vir.perception.color_key import detect_color_key


def _key() -> AppearanceKey:
    return AppearanceKey(
        handle_id="h1",
        state=HandleState.default,
        key_type="color",
        color_hsv_min=(0, 200, 200),
        color_hsv_max=(10, 255, 255),
    )


def _canvas(height: int = 80, width: int = 100) -> np.ndarray:
    rng = np.random.default_rng(0)
    return rng.integers(0, 40, size=(height, width, 3), dtype=np.uint8)


def test_centroid_subpixel_accuracy() -> None:
    """A rasterized disc centroid is accurate to better than 0.3 px."""
    image = _canvas()
    center = (30.4, 25.6)
    ys, xs = np.mgrid[0 : image.shape[0], 0 : image.shape[1]]
    mask = (xs - center[0]) ** 2 + (ys - center[1]) ** 2 <= 6.0**2
    image[mask] = (255, 0, 0)
    detections = detect_color_key(image, _key())
    assert len(detections) == 1
    assert abs(detections[0].uv_px[0] - center[0]) < 0.3
    assert abs(detections[0].uv_px[1] - center[1]) < 0.3


def test_two_blobs_two_detections() -> None:
    """Two separated blobs yield two detections with relative confidence."""
    image = _canvas()
    ys, xs = np.mgrid[0 : image.shape[0], 0 : image.shape[1]]
    for cx, cy, radius in ((20.0, 20.0, 5.0), (65.0, 45.0, 7.0)):
        image[(xs - cx) ** 2 + (ys - cy) ** 2 <= radius**2] = (255, 0, 0)
    detections = detect_color_key(image, _key())
    assert len(detections) == 2
    assert max(detection.confidence for detection in detections) == 1.0
    assert min(detection.confidence for detection in detections) < 1.0


def test_no_target_returns_empty() -> None:
    """No matching color returns an empty list, never a missing observation."""
    assert detect_color_key(_canvas(), _key()) == []
