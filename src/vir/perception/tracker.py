"""CSRT tracker wrapper with periodic reseeding policy."""

from __future__ import annotations

import math

import cv2
import numpy as np

RESEED_EVERY_N = 5
RESEED_DEVIATION_PX = 2.0


def should_reseed(frame_i: int, det_px: tuple[float, float], trk_px: tuple[float, float]) -> bool:
    """Reseed every fifth frame or when detection and tracker diverge by >2 px."""
    if frame_i % RESEED_EVERY_N == 0:
        return True
    return math.hypot(det_px[0] - trk_px[0], det_px[1] - trk_px[1]) > RESEED_DEVIATION_PX


def _bbox_to_csrt(bbox_px: tuple[float, float, float, float]) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = bbox_px
    width = max(1, int(round(x1 - x0 + 1)))
    height = max(1, int(round(y1 - y0 + 1)))
    return int(round(x0)), int(round(y0)), width, height


class TrackerWrapper:
    """Thin CSRT wrapper that can be seeded and updated frame by frame."""

    def __init__(self) -> None:
        self.tracker: object | None = None
        self.bbox_px: tuple[float, float, float, float] | None = None

    def seed(self, img: np.ndarray, bbox_px: tuple[float, float, float, float]) -> None:
        """Initialize the tracker on a bounding box."""
        self.tracker = cv2.TrackerCSRT_create()
        self.bbox_px = bbox_px
        self.tracker.init(np.ascontiguousarray(img.astype(np.uint8)), _bbox_to_csrt(bbox_px))

    def update(self, img: np.ndarray) -> tuple[tuple[float, float], bool]:
        """Update the tracker and return its center and success flag."""
        if self.tracker is None:
            raise RuntimeError("tracker must be seeded before update")
        ok, box = self.tracker.update(np.ascontiguousarray(img.astype(np.uint8)))
        if not ok:
            return (float("nan"), float("nan")), False
        x, y, width, height = (float(value) for value in box)
        self.bbox_px = (x, y, x + width - 1.0, y + height - 1.0)
        return (x + width / 2.0, y + height / 2.0), True
