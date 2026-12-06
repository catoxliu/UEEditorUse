"""UE S2 input-probe wrapper: quantify Slate merge behaviour without copying logic."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from vir_platform_win.probe import evaluate_probe

FOCUS_STEP = {
    "step": 1,
    "name": "focus_swallowed",
    "displacement_px": 0.0,
    "repeat_displacement_px": 0.0,
}


def quantify_merge(intent_ts: Sequence[float], obs_ts: Sequence[float]) -> dict[str, Any]:
    """Estimate effective sample rate, merge window and nonlinearity from timestamps."""
    obs = np.asarray(obs_ts, dtype=np.float64)
    intent = np.asarray(intent_ts, dtype=np.float64)
    if len(obs) < 2:
        return {"effective_rate_hz": 0.0, "merge_window_ms": 0.0, "nonlinear": False}
    intervals = np.diff(obs)
    median = float(np.median(intervals))
    effective_rate = 1.0 / median if median > 1e-12 else 0.0
    merge_window_ms = median * 1000.0
    nonlinear = bool(intervals.max() > 1.5 * max(intervals.min(), 1e-12))
    if len(intent) >= 2:
        intent_interval = float(np.median(np.diff(np.asarray(intent, dtype=np.float64))))
        if intent_interval > 1e-12:
            ratio = median / intent_interval
            merge_window_ms = ratio * intent_interval * 1000.0
    return {
        "effective_rate_hz": effective_rate,
        "merge_window_ms": merge_window_ms,
        "nonlinear": nonlinear,
    }


def run_ue_probe(
    steps_data: list[dict[str, Any]],
    intent_ts: Sequence[float],
    obs_ts: Sequence[float],
    sigma_px: float = 0.5,
    clock_domain: str = "os_monotonic",
    event_rate_hz: float = 120.0,
    focus_swallowed: bool | None = None,
    path: str = "ue",
) -> dict[str, Any]:
    """Wrap the platform probe and attach UE-specific merge and focus fields."""
    report = evaluate_probe(
        steps_data,
        sigma_px=sigma_px,
        clock_domain=clock_domain,
        event_rate_hz=event_rate_hz,
        path=path,
        merge_behavior=quantify_merge(intent_ts, obs_ts),
    )
    payload = report.model_dump()
    payload["clock_domain"] = clock_domain
    payload["focus_swallowed"] = focus_swallowed
    payload["merge_quant"] = quantify_merge(intent_ts, obs_ts)
    payload["focus_swallow_step_present"] = any(
        step.get("name") == FOCUS_STEP["name"] for step in steps_data
    )
    return payload
