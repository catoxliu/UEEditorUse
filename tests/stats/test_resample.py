"""Acceptance tests for intent resampling."""

import numpy as np

from vir.contracts.intent import Button, IntentEvent, IntentKind, Phase
from vir.stats.resample import resample_intent


def _events(times: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> list[IntentEvent]:
    return [
        IntentEvent(
            t=float(t),
            x=float(x),
            y=float(y),
            button=Button.left,
            kind=IntentKind.move,
            phase=Phase.drag,
        )
        for t, x, y in zip(times, xs, ys, strict=True)
    ]


def test_resample_matches_linear_ground_truth() -> None:
    """Piecewise-linear intent is interpolated exactly at frame times."""
    times = np.array([0.0, 0.5, 1.0])
    events = _events(times, np.array([0.0, 0.25, 0.5]), np.array([0.1, 0.2, 0.3]))
    frame_times = np.array([0.0, 0.25, 0.75, 1.0])
    result = resample_intent(events, frame_times)
    np.testing.assert_allclose(result[:, 0], [0.0, 0.125, 0.375, 0.5])
    np.testing.assert_allclose(result[:, 1], [0.1, 0.15, 0.25, 0.3])


def test_resample_clamps_outside() -> None:
    """Frame times outside the intent range are clamped to endpoints."""
    events = _events(np.array([1.0, 2.0]), np.array([0.2, 0.6]), np.array([0.3, 0.7]))
    result = resample_intent(events, np.array([0.0, 1.5, 3.0]))
    np.testing.assert_allclose(result[0], [0.2, 0.3])
    np.testing.assert_allclose(result[1], [0.4, 0.5])
    np.testing.assert_allclose(result[2], [0.6, 0.7])
