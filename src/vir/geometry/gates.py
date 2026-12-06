"""Calibration quality gates and validity derivation (SPEC §5.3.4)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Literal

import numpy as np

from vir.geometry.homography import HomographySolution

HOLDOUT_PX_LIMIT = 1.0
HOLDOUT_WORLD_LIMIT_M = 0.005
CONDITION_LIMIT = 100.0
LENGTH_REL_LIMIT = 0.01
MIN_HOLDOUT_POINTS = 2

Validity = Literal["full", "pixel_only", "invalid"]
INVALID_GATES = {"degenerate", "condition"}


def _flatten(values: Sequence[float] | None) -> np.ndarray:
    if values is None:
        return np.asarray([], dtype=np.float64)
    return np.asarray(values, dtype=np.float64).reshape(-1)


def _condition_number(sol: HomographySolution | Any) -> float:
    if isinstance(sol, (int, float)):
        return float(sol)
    return float(sol.condition_number)


def _is_degenerate(sol: HomographySolution | Any) -> bool:
    matrix = getattr(sol, "H", None)
    if matrix is None:
        return False
    H = np.asarray(matrix, dtype=np.float64)
    if H.shape != (3, 3):
        return True
    if not np.all(np.isfinite(H)):
        return True
    if abs(H[2, 2] - 1.0) > 1e-6:
        return True
    return bool(abs(np.linalg.det(H)) < 1e-12)


def run_gates(
    sol: HomographySolution | Any,
    holdout_px_err: Sequence[float] | None,
    holdout_world_err: Sequence[float] | None,
    known_length_rel_err: Sequence[float] | None,
) -> list[str]:
    """Return the list of failed gate codes in SPEC table order."""
    px_errors = _flatten(holdout_px_err)
    world_errors = _flatten(holdout_world_err)
    length_errors = _flatten(known_length_rel_err)

    failures: list[str] = []
    if len(px_errors) and float(px_errors.max()) >= HOLDOUT_PX_LIMIT:
        failures.append("holdout_px")
    if len(world_errors) and float(world_errors.max()) >= HOLDOUT_WORLD_LIMIT_M:
        failures.append("holdout_world")
    if _condition_number(sol) >= CONDITION_LIMIT:
        failures.append("condition")
    if len(length_errors) and bool(np.any(np.abs(length_errors) >= LENGTH_REL_LIMIT)):
        failures.append("length_consistency")
    if _is_degenerate(sol):
        failures.append("degenerate")
    if min(len(px_errors), len(world_errors)) < MIN_HOLDOUT_POINTS:
        failures.append("no_holdout")
    return failures


def derive_validity(failures: Sequence[str]) -> Validity:
    """Map gate failures to the frozen validity enum."""
    failure_set = set(failures)
    if failure_set & INVALID_GATES:
        return "invalid"
    if not failure_set:
        return "full"
    return "pixel_only"


def sigma_h_rel(
    holdout_world_err: Sequence[float] | None,
    known_lengths: Sequence[float] | Sequence[dict] | None,
) -> float:
    """Compute H relative uncertainty as RMS world residual over mean known length."""
    world_errors = _flatten(holdout_world_err)
    if len(world_errors) == 0 or not known_lengths:
        return float("inf")
    lengths: list[float] = []
    for item in known_lengths:
        if isinstance(item, dict):
            lengths.append(float(item["length_m"]))
        else:
            lengths.append(float(item))
    mean_length = float(np.mean(lengths))
    if mean_length <= 0.0:
        return float("inf")
    rms = float(np.sqrt(np.mean(world_errors**2)))
    return rms / mean_length
