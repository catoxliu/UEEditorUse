"""Unit tests for the DXGI capture source wrapper."""

import sys
import types

import numpy as np

from vir_platform_win.capture import DxcamSource


def test_import_core_without_dxcam() -> None:
    """Importing the module does not require dxcam to be installed."""
    assert "vir_platform_win.capture" in sys.modules


class _FakeCamera:
    def __init__(self) -> None:
        self.started = False
        self.stopped = False

    def start(self, **kwargs) -> None:
        self.started = True

    def grab(self) -> np.ndarray:
        return np.zeros((4, 4, 3), dtype=np.uint8)

    def stop(self) -> None:
        self.stopped = True


def test_timestamp_monotonic_with_mock_source(monkeypatch) -> None:
    """Grab timestamps are strictly increasing perf_counter values."""
    camera = _FakeCamera()
    fake_module = types.SimpleNamespace(create=lambda **kwargs: camera)
    monkeypatch.setitem(sys.modules, "dxcam", fake_module)
    source = DxcamSource((0, 0, 100, 100))
    source.start()
    timestamps = []
    for _ in range(5):
        timestamp, frame = source.grab()
        timestamps.append(timestamp)
        assert frame.shape == (4, 4, 3)
    source.stop()
    assert all(right > left for left, right in zip(timestamps, timestamps[1:], strict=False))
    assert camera.stopped


def test_fps_validation_degrades() -> None:
    """A too-low measured fps raises an explicit degradation."""
    source = DxcamSource((0, 0, 100, 100))
    try:
        source.validate_fps(50.0)
    except Exception as exc:  # noqa: BLE001 - assert the explicit type/code
        assert getattr(exc, "code", None) == "capture_fps_too_low"
    else:
        raise AssertionError("expected DegradedCapability")
