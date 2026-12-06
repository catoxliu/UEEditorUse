"""HSV color-key detector with sub-pixel connected-component centroids."""

from __future__ import annotations

import cv2
import numpy as np

from vir.contracts.project import AppearanceKey
from vir.perception import Detection

MIN_COMPONENT_AREA = 9


def detect_color_key(img_rgb: np.ndarray, key: AppearanceKey) -> list[Detection]:
    """Detect color-keyed blobs and return their centroids and bounding boxes."""
    if key.color_hsv_min is None or key.color_hsv_max is None:
        return []
    image = np.asarray(img_rgb)
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("img_rgb must be HxWx3")
    hsv = cv2.cvtColor(image.astype(np.uint8), cv2.COLOR_RGB2HSV)
    lower = np.asarray(key.color_hsv_min, dtype=np.uint8)
    upper = np.asarray(key.color_hsv_max, dtype=np.uint8)
    mask = cv2.inRange(hsv, lower, upper)
    kernel = np.ones((3, 3), dtype=np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    detections: list[Detection] = []
    areas: list[float] = []
    components: list[tuple[int, int, int, int, int]] = []
    for label in range(1, count):
        area = int(stats[label, cv2.CC_STAT_AREA])
        if area < MIN_COMPONENT_AREA:
            continue
        components.append((label, area, *stats[label, :4]))
        areas.append(float(area))
    if not components:
        return []
    largest = max(areas)
    for label, area, x, y, width, height in components:
        ys, xs = np.nonzero(labels == label)
        if len(xs) == 0:
            continue
        centroid = (float(xs.mean()), float(ys.mean()))
        detections.append(
            Detection(
                uv_px=centroid,
                bbox_px=(float(x), float(y), float(x + width - 1), float(y + height - 1)),
                confidence=float(area / largest),
            )
        )
    detections.sort(key=lambda detection: (detection.uv_px[1], detection.uv_px[0]))
    return detections
