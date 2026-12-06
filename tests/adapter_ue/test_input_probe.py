"""Acceptance tests for the UE input-probe wrapper."""

import numpy as np

from vir_adapter_ue.input_probe import quantify_merge, run_ue_probe


def _steps() -> list[dict]:
    return [
        {
            "step": 1,
            "name": "focus_swallowed",
            "displacement_px": 0.0,
            "repeat_displacement_px": 0.0,
        },
        {
            "step": 3,
            "name": "single_move",
            "displacement_px": 10.0,
            "repeat_displacement_px": 10.2,
        },
        {
            "step": 5,
            "name": "drag",
            "displacement_px": 12.0,
            "repeat_displacement_px": 12.3,
        },
    ]


def test_merge_quantification_synthetic() -> None:
    """120 Hz intent observed at 60 Hz quantifies to about 60 Hz."""
    intent = np.arange(0.0, 1.0, 1.0 / 120.0)
    observed = np.arange(0.0, 1.0, 1.0 / 60.0)
    result = quantify_merge(intent, observed)
    assert abs(result["effective_rate_hz"] - 60.0) < 1.0
    assert result["merge_window_ms"] > 0.0


def test_clock_domain_declared() -> None:
    """The wrapper always emits a clock domain."""
    payload = run_ue_probe(_steps(), [0.0, 0.01], [0.0, 0.02], clock_domain="engine_tick")
    assert payload["clock_domain"] == "engine_tick"


def test_focus_swallow_step_present() -> None:
    """The focus-swallow step is represented explicitly."""
    payload = run_ue_probe(_steps(), [0.0, 0.01], [0.0, 0.02], focus_swallowed=True)
    assert payload["focus_swallow_step_present"]
    assert payload["focus_swallowed"] is True
