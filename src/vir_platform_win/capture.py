"""DXGI capture source with lazily imported dxcam backend."""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from vir.errors import DegradedCapability

MIN_FPS = 55.0


class DxcamSource:
    """FrameSource implementation backed by dxcam."""

    def __init__(
        self,
        region: tuple[int, int, int, int],
        target_fps: int = 60,
        camera_factory: Any = None,
    ) -> None:
        self.region = region
        self.target_fps = target_fps
        self.camera_factory = camera_factory
        self.camera: Any = None

    def start(self) -> None:
        """Create and start the capture backend."""
        if self.camera is None:
            if self.camera_factory is not None:
                self.camera = self.camera_factory()
            else:
                import dxcam

                self.camera = dxcam.create(
                    region=self.region, output_color="RGB", target_fps=self.target_fps
                )
        start = getattr(self.camera, "start", None)
        if start is not None:
            start(target_fps=self.target_fps, video_mode=True)

    def grab(self) -> tuple[float, np.ndarray]:
        """Return (perf_counter timestamp, RGB uint8 frame)."""
        if self.camera is None:
            raise RuntimeError("capture source must be started before grab")
        for _ in range(100):
            frame = self.camera.grab()
            timestamp = time.perf_counter()
            if frame is not None:
                array = np.asarray(frame, dtype=np.uint8)
                return timestamp, array
            time.sleep(0.001)
        raise DegradedCapability("capture_timeout", "dxcam produced no frame")

    def stop(self) -> None:
        """Stop the capture backend."""
        if self.camera is not None:
            stop = getattr(self.camera, "stop", None)
            if stop is not None:
                stop()
            self.camera = None

    def validate_fps(self, measured_fps: float) -> None:
        """Raise the explicit degradation when measured fps is too low."""
        if measured_fps < MIN_FPS:
            raise DegradedCapability(
                "capture_fps_too_low",
                f"measured {measured_fps:.1f} fps < {MIN_FPS:.0f} fps",
            )
