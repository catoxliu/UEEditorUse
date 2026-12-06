"""Acceptance tests for A12 AppearanceChange."""

from dataclasses import dataclass

import numpy as np

from tests.assertions.conftest import tolerance_rows
from vir.assertions import PredicateContext
from vir.assertions.a12_appearance_change import evaluate
from vir.contracts.observation import HandleState
from vir.contracts.results import Status


@dataclass
class _NoiseFloor:
    mad_map: np.ndarray
    p0: float = 0.0
    sigma_rnd_px: float = 0.5
    n_frames: int = 60


def _ctx(ctx, crops, p0=0.0):
    return PredicateContext(
        viewport_size=ctx.viewport_size,
        sigma_inputs=ctx.sigma_inputs,
        noise_floor=_NoiseFloor(mad_map=np.zeros((8, 8)), p0=p0),
        baseline_crops=crops,
    )


def _row(spec, calib, ctx):
    return tolerance_rows(spec, calib, ctx)["A12"]


def test_state_color_change_passes(spec, ctx, calib) -> None:
    """A blue-to-yellow state change is a clear visual response."""
    blue = np.full((20, 20, 3), (0, 0, 255), dtype=np.uint8)
    yellow = np.full((20, 20, 3), (255, 255, 0), dtype=np.uint8)
    context = _ctx(ctx, {HandleState.default: blue, HandleState.hover: yellow})
    result = evaluate(None, spec, _row(spec, calib, ctx), calib, context)
    assert result.status is Status.PASS
    assert result.value > 0.9


def test_no_change_fails(spec, ctx, calib) -> None:
    """An unchanged appearance is a missing feedback signal."""
    blue = np.full((20, 20, 3), (0, 0, 255), dtype=np.uint8)
    context = _ctx(ctx, {HandleState.default: blue, HandleState.hover: blue.copy()})
    result = evaluate(None, spec, _row(spec, calib, ctx), calib, context)
    assert result.status is Status.FAIL
    assert result.value == 0.0


def test_global_brightness_1pct_not_flagged(spec, ctx, calib) -> None:
    """A 2-level global brightness change stays below the gray threshold."""
    blue = np.full((20, 20, 3), (10, 10, 200), dtype=np.uint8)
    brighter = np.clip(blue.astype(int) + 2, 0, 255).astype(np.uint8)
    context = _ctx(ctx, {HandleState.default: blue, HandleState.hover: brighter})
    result = evaluate(None, spec, _row(spec, calib, ctx), calib, context)
    assert result.value == 0.0
    assert result.status is Status.FAIL


def test_missing_baseline_skipped(spec, ctx, calib) -> None:
    """Without a default baseline crop A12 cannot run."""
    context = _ctx(ctx, {HandleState.hover: np.zeros((10, 10, 3), dtype=np.uint8)})
    result = evaluate(None, spec, _row(spec, calib, ctx), calib, context)
    assert result.status is Status.SKIPPED
    assert result.reason == "baseline_missing"


def test_missing_noise_floor_skipped(spec, ctx, calib) -> None:
    """Without a noise floor A12 cannot set a significance threshold."""
    context = PredicateContext(
        viewport_size=ctx.viewport_size,
        sigma_inputs=ctx.sigma_inputs,
        baseline_crops={},
    )
    result = evaluate(None, spec, _row(spec, calib, ctx), calib, context)
    assert result.status is Status.SKIPPED
    assert result.reason == "noise_floor_missing"
