"""Multi-scale normalized cross-correlation template detector."""

from __future__ import annotations

from collections.abc import Sequence

import cv2
import numpy as np

from vir.perception import Detection

PEAK_THRESHOLD = 0.7
COARSE_FACTOR = 2


def _gray(image: np.ndarray) -> np.ndarray:
    array = np.asarray(image)
    if array.ndim == 3:
        return cv2.cvtColor(array.astype(np.uint8), cv2.COLOR_RGB2GRAY)
    return array.astype(np.float64)


def _parabolic_offset(left: float, center: float, right: float) -> float:
    denominator = left - 2.0 * center + right
    if abs(denominator) < 1e-12:
        return 0.0
    return float(0.5 * (left - right) / denominator)


def _subpixel_peak(response: np.ndarray, x: int, y: int) -> tuple[float, float]:
    dx = 0.0
    dy = 0.0
    if 0 < x < response.shape[1] - 1:
        dx = _parabolic_offset(response[y, x - 1], response[y, x], response[y, x + 1])
    if 0 < y < response.shape[0] - 1:
        dy = _parabolic_offset(response[y - 1, x], response[y, x], response[y + 1, x])
    return dx, dy


def detect_template(
    img_rgb: np.ndarray, template: np.ndarray, scales: Sequence[float]
) -> Detection | None:
    """Locate a template at one of the given scales, returning the best match."""
    image_gray = _gray(img_rgb)
    template_gray = _gray(template)
    if image_gray.shape[0] < template_gray.shape[0] or image_gray.shape[1] < template_gray.shape[1]:
        return None

    coarse_size = (
        max(1, image_gray.shape[1] // COARSE_FACTOR),
        max(1, image_gray.shape[0] // COARSE_FACTOR),
    )
    coarse_image = cv2.resize(image_gray, coarse_size, interpolation=cv2.INTER_AREA)
    best_scale: float | None = None
    best_coarse = (-1.0, 0, 0)
    for scale in scales:
        if scale <= 0.0:
            continue
        width = max(1, int(round(template_gray.shape[1] * scale)))
        height = max(1, int(round(template_gray.shape[0] * scale)))
        if width > image_gray.shape[1] or height > image_gray.shape[0]:
            continue
        scaled = cv2.resize(template_gray, (width, height), interpolation=cv2.INTER_AREA)
        coarse_template = cv2.resize(
            scaled,
            (max(1, width // COARSE_FACTOR), max(1, height // COARSE_FACTOR)),
            interpolation=cv2.INTER_AREA,
        )
        if (
            coarse_template.shape[0] > coarse_image.shape[0]
            or coarse_template.shape[1] > coarse_image.shape[1]
        ):
            continue
        response = cv2.matchTemplate(coarse_image, coarse_template, cv2.TM_CCOEFF_NORMED)
        _, peak, _, location = cv2.minMaxLoc(response)
        if peak > best_coarse[0]:
            best_coarse = (float(peak), int(location[0]), int(location[1]))
            best_scale = float(scale)
    if best_scale is None:
        return None

    coarse_x = best_coarse[1] * COARSE_FACTOR
    coarse_y = best_coarse[2] * COARSE_FACTOR
    best_fine: tuple[float, float, float, float, int, int, np.ndarray] | None = None
    for refinement in (1.0, 0.96, 1.04, 0.92, 1.08):
        scale = best_scale * refinement
        width = max(1, int(round(template_gray.shape[1] * scale)))
        height = max(1, int(round(template_gray.shape[0] * scale)))
        if width > image_gray.shape[1] or height > image_gray.shape[0]:
            continue
        scaled = cv2.resize(template_gray, (width, height), interpolation=cv2.INTER_AREA)
        margin = 12
        x0 = max(0, coarse_x - margin)
        y0 = max(0, coarse_y - margin)
        x1 = min(image_gray.shape[1], coarse_x + width + margin)
        y1 = min(image_gray.shape[0], coarse_y + height + margin)
        roi = image_gray[y0:y1, x0:x1]
        if roi.shape[0] < height or roi.shape[1] < width:
            roi = image_gray
            x0 = 0
            y0 = 0
        response = cv2.matchTemplate(roi, scaled, cv2.TM_CCOEFF_NORMED)
        _, peak, _, location = cv2.minMaxLoc(response)
        if best_fine is None or peak > best_fine[0]:
            best_fine = (
                float(peak),
                scale,
                float(width),
                float(height),
                int(x0),
                int(y0),
                response,
            )
    if best_fine is None:
        return None
    peak, _scale, width, height, x0, y0, response = best_fine
    if peak < PEAK_THRESHOLD:
        return None
    _, _, _, location = cv2.minMaxLoc(response)
    x = location[0]
    y = location[1]
    dx, dy = _subpixel_peak(response, x, y)
    top_left_x = x0 + x + dx
    top_left_y = y0 + y + dy
    center = (top_left_x + width / 2.0, top_left_y + height / 2.0)
    return Detection(
        uv_px=(float(center[0]), float(center[1])),
        bbox_px=(
            float(top_left_x),
            float(top_left_y),
            float(top_left_x + width - 1),
            float(top_left_y + height - 1),
        ),
        confidence=float(peak),
    )
