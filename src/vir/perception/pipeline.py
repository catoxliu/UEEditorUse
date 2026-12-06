"""Perception pipeline: color keys -> template -> tracker identity -> states."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import numpy as np

from vir.contracts.observation import HandleState, Observation
from vir.contracts.project import AppearanceKey
from vir.contracts.trace import FrameObservations
from vir.errors import DegradedCapability
from vir.perception import Detection
from vir.perception.color_key import detect_color_key
from vir.perception.hash import phash64
from vir.perception.identity import assign_ids
from vir.perception.template import detect_template
from vir.perception.tracker import TrackerWrapper, should_reseed


class PerceptionPipeline:
    """Detect, identify and classify handles frame by frame."""

    def __init__(
        self,
        keys: list[AppearanceKey],
        templates: dict[str, np.ndarray] | None = None,
        viewport_size: tuple[int, int] = (1280, 720),
    ) -> None:
        self.keys = keys
        self.templates = templates or {}
        self.viewport_size = viewport_size
        self.previous: list[Observation] = []
        self.trackers: dict[str, TrackerWrapper] = {}
        self.level_c: Callable[[np.ndarray], list[Detection]] | None = None

    @classmethod
    def init_from_keys(
        cls,
        keys: list[AppearanceKey],
        templates: dict[str, np.ndarray] | None = None,
        viewport_size: tuple[int, int] = (1280, 720),
    ) -> PerceptionPipeline:
        """Create a pipeline from S5 appearance keys."""
        return cls(keys, templates=templates, viewport_size=viewport_size)

    def register_level_c(self, handler: Callable[[np.ndarray], list[Detection]]) -> None:
        """Register an optional level-C detector."""
        self.level_c = handler

    def run_level_c(self, image: np.ndarray) -> list[Detection]:
        """Run level C or raise the explicit degradation."""
        if self.level_c is None:
            raise DegradedCapability("level_c_not_installed", "no level-C detector registered")
        return self.level_c(image)

    def _crop(self, image: np.ndarray, detection: Detection) -> np.ndarray | None:
        x0, y0, x1, y1 = (int(round(value)) for value in detection.bbox_px)
        x0 = max(0, x0)
        y0 = max(0, y0)
        x1 = min(image.shape[1], x1 + 1)
        y1 = min(image.shape[0], y1 + 1)
        if x1 <= x0 or y1 <= y0:
            return None
        return image[y0:y1, x0:x1]

    def _detect_level_a(self, image: np.ndarray) -> list[tuple[Detection, HandleState]]:
        found: list[tuple[Detection, HandleState]] = []
        for key in self.keys:
            if key.color_hsv_min is None or key.color_hsv_max is None:
                continue
            for detection in detect_color_key(image, key):
                found.append((detection, key.state))
        return found

    def _detect_level_b(self, image: np.ndarray) -> list[tuple[Detection, HandleState]]:
        found: list[tuple[Detection, HandleState]] = []
        for key in self.keys:
            template = self.templates.get(key.handle_id)
            if template is None and key.template_ref is not None:
                template = self.templates.get(key.template_ref)
            if template is None:
                continue
            detection = detect_template(image, template, key.template_scales)
            if detection is not None:
                found.append((detection, key.state))
        return found

    def process_frame(self, t: float, index: int, img: np.ndarray) -> FrameObservations:
        """Process one RGB frame into contract-valid observations."""
        image = np.asarray(img)
        found = self._detect_level_a(image)
        if not found:
            found = self._detect_level_b(image)

        enriched: list[tuple[Detection, HandleState]] = []
        for detection, state in found:
            crop = self._crop(image, detection)
            appearance = phash64(crop) if crop is not None else detection.appearance
            enriched.append((replace(detection, appearance=appearance), state))

        detections = [detection for detection, _ in enriched]
        observations = assign_ids(self.previous, detections, self.viewport_size)
        width, height = self.viewport_size
        for observation in observations:
            if observation.uv is None:
                continue
            point = np.array([observation.uv[0] * width, observation.uv[1] * height])
            nearest_index = None
            nearest_distance = float("inf")
            for det_index, detection in enumerate(detections):
                distance = float(
                    np.linalg.norm(point - np.array(detection.uv_px))
                )
                if distance < nearest_distance:
                    nearest_distance = distance
                    nearest_index = det_index
            if nearest_index is not None and nearest_distance < 2.0:
                observation.state = enriched[nearest_index][1]

        self.previous = observations
        self._update_trackers(image, observations)
        return FrameObservations(t=float(t), frame_index=index, observations=observations)

    def _update_trackers(self, image: np.ndarray, observations: list[Observation]) -> None:
        width, height = self.viewport_size
        for observation in observations:
            if observation.uv is None or observation.bbox is None:
                self.trackers.pop(observation.id, None)
                continue
            point = (observation.uv[0] * width, observation.uv[1] * height)
            bbox = (
                observation.bbox[0] * width,
                observation.bbox[1] * height,
                observation.bbox[2] * width,
                observation.bbox[3] * height,
            )
            tracker = self.trackers.get(observation.id)
            if tracker is None:
                tracker = TrackerWrapper()
                tracker.seed(image, bbox)
                self.trackers[observation.id] = tracker
                continue
            tracked, ok = tracker.update(image)
            if not ok:
                tracker.seed(image, bbox)
            elif should_reseed(len(self.previous), point, tracked):
                tracker.seed(image, bbox)
