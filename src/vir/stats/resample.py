"""Resample discrete intent events onto frame timestamps."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from vir.contracts.intent import IntentEvent

FloatArray = NDArray[np.float64]


def resample_intent(intent: list[IntentEvent], frame_times: NDArray[np.float64]) -> FloatArray:
    """Linearly interpolate intent x/y at frame times, clamping outside its range."""
    if not intent:
        raise ValueError("cannot resample an empty intent list")
    frame_t = np.asarray(frame_times, dtype=np.float64)
    if frame_t.ndim != 1:
        raise ValueError("frame_times must be 1D")
    times = np.asarray([event.t for event in intent], dtype=np.float64)
    xs = np.asarray([event.x for event in intent], dtype=np.float64)
    ys = np.asarray([event.y for event in intent], dtype=np.float64)
    if np.any(np.diff(times) < 0):
        raise ValueError("intent times must be non-decreasing")
    return np.column_stack(
        [
            np.interp(frame_t, times, xs),
            np.interp(frame_t, times, ys),
        ]
    )
