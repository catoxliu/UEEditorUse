"""Acceptance tests for lag estimation."""

import numpy as np

from vir.stats.lag import estimate_lag


def _signals(delay_s: float, speed: float = 200.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    t = np.arange(0.0, 2.0, 1.0 / 120.0)
    c = np.column_stack([speed * t, np.zeros_like(t)])
    lead = np.interp(t - delay_s, t, c[:, 0])
    h = np.column_stack([lead, np.zeros_like(t)])
    return h, c, t


def test_lag_recovers_known_delay() -> None:
    """A synthetic 33 ms delay is recovered within 2 ms on a uniform segment."""
    h, c, t = _signals(0.033)
    result = estimate_lag(h, c, t, drag_axis=np.array([1.0, 0.0]))
    assert result.uniform_segment
    assert abs(result.delta_s - 0.033) <= 0.002
    assert result.corr > 0.99


def test_lag_no_uniform_segment_flag() -> None:
    """A continuously varying speed yields uniform_segment=False."""
    t = np.arange(0.0, 2.0, 1.0 / 120.0)
    position = 200.0 * t + 40.0 * np.sin(2.0 * np.pi * 3.0 * t)
    c = np.column_stack([position, np.zeros_like(t)])
    h = np.column_stack([np.interp(t - 0.033, t, position), np.zeros_like(t)])
    result = estimate_lag(h, c, t, drag_axis=np.array([1.0, 0.0]))
    assert not result.uniform_segment


def test_lag_projects_along_axis() -> None:
    """Only the component along the drag axis contributes to the estimate."""
    h, c, t = _signals(0.033)
    diagonal = np.array([1.0, 1.0]) / np.sqrt(2.0)
    result = estimate_lag(h, c, t, drag_axis=diagonal)
    assert abs(result.delta_s - 0.033) <= 0.002
