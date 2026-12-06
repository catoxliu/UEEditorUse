"""Acceptance tests for template matching."""

import numpy as np

from vir.perception.template import detect_template


def _scene(scale: float = 1.0, present: bool = True):
    rng = np.random.default_rng(0)
    template = rng.integers(0, 256, size=(20, 24, 3), dtype=np.uint8)
    image = rng.integers(0, 60, size=(120, 160, 3), dtype=np.uint8)
    true_center = (80.0, 60.0)
    if present:
        import cv2

        width = int(round(template.shape[1] * scale))
        height = int(round(template.shape[0] * scale))
        scaled = cv2.resize(template, (width, height), interpolation=cv2.INTER_AREA)
        x = int(round(true_center[0] - width / 2))
        y = int(round(true_center[1] - height / 2))
        image[y : y + height, x : x + width] = scaled
    return image, template, true_center


def test_template_locates_within_0_5px() -> None:
    """A 1:1 template is located within 0.5 px."""
    image, template, center = _scene()
    detection = detect_template(image, template, [0.75, 1.0, 1.25])
    assert detection is not None
    assert abs(detection.uv_px[0] - center[0]) < 0.5
    assert abs(detection.uv_px[1] - center[1]) < 0.5


def test_scale_robust() -> None:
    """A 1.2x target is found when 1.25 is in the scale list."""
    image, template, center = _scene(scale=1.2)
    detection = detect_template(image, template, [0.75, 1.0, 1.25])
    assert detection is not None
    assert abs(detection.uv_px[0] - center[0]) < 2.0
    assert abs(detection.uv_px[1] - center[1]) < 2.0


def test_absent_returns_none() -> None:
    """A scene without the template returns None."""
    image, template, _ = _scene(present=False)
    assert detect_template(image, template, [0.75, 1.0, 1.25]) is None
