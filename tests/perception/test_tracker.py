"""Acceptance tests for the tracker wrapper."""

import numpy as np

from vir.perception.tracker import TrackerWrapper, should_reseed


def _frame(center: tuple[float, float]) -> np.ndarray:
    image = np.zeros((120, 160, 3), dtype=np.uint8)
    x, y = int(round(center[0])), int(round(center[1]))
    image[max(0, y - 10) : y + 10, max(0, x - 10) : x + 10] = (220, 60, 40)
    image[y - 3 : y + 3, x - 3 : x + 3] = (250, 250, 250)
    return image


def test_tracks_moving_blob_60_frames() -> None:
    """The tracker follows a moving blob within 2 px for 60 frames."""
    tracker = TrackerWrapper()
    start = (40.0, 60.0)
    tracker.seed(_frame(start), (30.0, 50.0, 50.0, 70.0))
    errors = []
    for index in range(1, 61):
        center = (start[0] + index, start[1])
        point, ok = tracker.update(_frame(center))
        assert ok
        errors.append(np.hypot(point[0] - center[0], point[1] - center[1]))
    assert max(errors) < 2.0


def test_reseed_policy_every_5() -> None:
    """Every fifth frame forces a reseed."""
    assert should_reseed(0, (0.0, 0.0), (0.0, 0.0))
    assert should_reseed(5, (0.0, 0.0), (0.0, 0.0))
    assert not should_reseed(4, (0.0, 0.0), (0.0, 0.0))


def test_reseed_on_deviation() -> None:
    """A >2 px detection/tracker divergence forces a reseed."""
    assert should_reseed(3, (10.0, 0.0), (7.5, 0.0))
    assert not should_reseed(3, (10.0, 0.0), (8.5, 0.0))
