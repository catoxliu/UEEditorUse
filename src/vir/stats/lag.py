"""Estimate observation lag by projecting along the drag axis and scanning delta."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

FloatArray = NDArray[np.float64]

UNIFORM_WINDOW_S = 0.2
UNIFORM_SPEED_RATIO = 0.15
MIN_UNIFORM_SAMPLES = 10


@dataclass(frozen=True)
class LagResult:
    """Estimated delay between intent and observation plus fit quality."""

    delta_s: float
    corr: float
    uniform_segment: bool


def _as_signal(values: ArrayLike, name: str) -> FloatArray:
    array = np.asarray(values, dtype=np.float64)
    if array.ndim != 1:
        raise ValueError(f"{name} must be 1D")
    return array


def _uniform_mask(t: FloatArray, projected: FloatArray) -> NDArray[np.bool_]:
    count = len(t)
    mask = np.zeros(count, dtype=bool)
    for start in range(count):
        end = np.searchsorted(t, t[start] + UNIFORM_WINDOW_S, side="right")
        if end - start < 3:
            continue
        segment_t = t[start:end]
        segment_x = projected[start:end]
        velocities = np.diff(segment_x) / np.diff(segment_t)
        mean_speed = float(np.abs(velocities).mean())
        if mean_speed <= 1e-12:
            continue
        spread = float(velocities.max() - velocities.min())
        if spread / mean_speed < UNIFORM_SPEED_RATIO:
            mask[start:end] = True
    return mask


def _pearson(a: FloatArray, b: FloatArray) -> float:
    if len(a) < 2:
        return float("-inf")
    a_centered = a - a.mean()
    b_centered = b - b.mean()
    denominator = float(np.linalg.norm(a_centered) * np.linalg.norm(b_centered))
    if denominator <= 1e-12:
        return float("-inf")
    return float(a_centered @ b_centered / denominator)


def estimate_lag(
    h_px: ArrayLike,
    c_px: ArrayLike,
    t: ArrayLike,
    drag_axis: ArrayLike,
    delta_max_s: float = 0.2,
    step_s: float = 0.001,
) -> LagResult:
    """Estimate the delay that maximizes correlation along the drag axis."""
    h = np.asarray(h_px, dtype=np.float64)
    c = np.asarray(c_px, dtype=np.float64)
    times = _as_signal(t, "t")
    axis = np.asarray(drag_axis, dtype=np.float64).reshape(-1)
    if h.shape != c.shape or h.ndim != 2 or h.shape[1] != 2:
        raise ValueError("h_px and c_px must both have shape (F, 2)")
    if len(times) != len(h):
        raise ValueError("t must have one entry per sample")
    if axis.shape != (2,):
        raise ValueError("drag_axis must have two components")
    norm = float(np.linalg.norm(axis))
    if norm <= 1e-12:
        raise ValueError("drag_axis must be non-zero")
    axis = axis / norm
    if step_s <= 0 or delta_max_s < 0:
        raise ValueError("step_s must be positive and delta_max_s non-negative")

    h_proj = h @ axis
    c_proj = c @ axis
    uniform_mask = _uniform_mask(times, c_proj)
    uniform_segment = bool(uniform_mask.sum() >= MIN_UNIFORM_SAMPLES)
    # Plateaus cannot identify absolute delay; scan the full signal instead.
    mask = np.ones(len(times), dtype=bool)

    deltas = np.arange(0.0, delta_max_s + 0.5 * step_s, step_s)
    best_delta = 0.0
    best_corr = float("-inf")
    for delta in deltas:
        shifted = np.interp(times - delta, times, c_proj)
        corr = _pearson(h_proj[mask], shifted[mask])
        if corr > best_corr:
            best_corr = corr
            best_delta = float(delta)
    return LagResult(delta_s=best_delta, corr=best_corr, uniform_segment=uniform_segment)
