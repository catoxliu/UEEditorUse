"""A12: the handle visibly changes appearance in response to interaction."""

from __future__ import annotations

import math

import cv2
import numpy as np

from vir.assertions import PredicateContext
from vir.contracts.observation import HandleState
from vir.contracts.project import HandleSpec
from vir.contracts.results import PredicateResult, Status
from vir.contracts.trace import Trace
from vir.tolerance.derive import ToleranceRow

MIN_TAU = 0.02
MIN_GRAY_DELTA = 8.0


def _skip(row: ToleranceRow, reason: str, notes: list[str] | None = None) -> PredicateResult:
    return PredicateResult(
        predicate="A12",
        status=Status.SKIPPED,
        value=0.0,
        tau=row.tau,
        mdr=row.mdr,
        sigma=row.sigma_value,
        feasible=row.feasible,
        reason=reason,
        notes=notes or [],
    )


def _crop(ctx: PredicateContext, key: object) -> np.ndarray | None:
    crops = ctx.baseline_crops or {}
    value = crops.get(key)
    if value is None:
        value = crops.get(getattr(key, "value", str(key)))
    if value is None:
        return None
    return np.asarray(value)


def _gray(image: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    if image.ndim == 3:
        gray = cv2.cvtColor(image.astype(np.uint8), cv2.COLOR_RGB2GRAY)
    else:
        gray = image.astype(np.float64)
    if gray.shape != shape:
        gray = cv2.resize(gray, (shape[1], shape[0]), interpolation=cv2.INTER_AREA)
    return gray.astype(np.float64)


def evaluate(
    trace: Trace,
    spec: HandleSpec,
    row: ToleranceRow,
    calib: object | None,
    ctx: PredicateContext,
) -> PredicateResult:
    """Measure the fraction of significantly changed pixels between states."""
    del trace, spec, calib
    if ctx.noise_floor is None:
        return _skip(row, "noise_floor_missing", ["noise_floor_missing"])
    default_crop = _crop(ctx, HandleState.default)
    hover_crop = _crop(ctx, HandleState.hover)
    if default_crop is None or hover_crop is None:
        return _skip(row, "baseline_missing", ["baseline_missing"])

    default_gray = _gray(default_crop, hover_crop.shape[:2])
    hover_gray = _gray(hover_crop, default_gray.shape)
    mad_map = getattr(ctx.noise_floor, "mad_map", None)
    if mad_map is None:
        return _skip(row, "noise_floor_missing", ["mad_map_missing"])
    mad_local = float(np.median(np.asarray(mad_map, dtype=np.float64)))
    threshold = max(3.0 * 1.4826 * mad_local, MIN_GRAY_DELTA)
    changed = np.abs(hover_gray - default_gray) > threshold
    p = float(np.mean(changed))
    n_px = int(changed.size)
    p0 = float(getattr(ctx.noise_floor, "p0", 0.0))
    sigma = math.sqrt(max(p0 * (1.0 - p0), 0.0) / max(n_px, 1))
    tau = max(MIN_TAU, p0 + float(row.k) * sigma)
    status = Status.PASS if p > tau else Status.FAIL
    return PredicateResult(
        predicate="A12",
        status=status,
        value=p,
        tau=tau,
        mdr=row.mdr,
        sigma=sigma,
        feasible=row.feasible,
        notes=[
            f"changed_fraction={p:.4f}",
            f"gray_threshold={threshold:.2f}",
            f"p0={p0:.6f}",
        ],
    )
