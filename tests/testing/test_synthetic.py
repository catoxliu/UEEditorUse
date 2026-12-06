"""Acceptance tests for the synthetic trace factory."""

import numpy as np

from vir.contracts.trace import Trace
from vir.stats.lag import estimate_lag
from vir.stats.resample import resample_intent
from vir.testing.synthetic import (
    TARGET_HANDLE_ID,
    make_calibration,
    make_drag_trace,
    trace_to_px_arrays,
)


def test_factory_contract_valid() -> None:
    """Factory output passes the frozen Trace contract."""
    trace = make_drag_trace()
    assert Trace.model_validate_json(trace.model_dump_json()) == trace
    _, points = trace_to_px_arrays(trace)
    assert points.shape[0] == len(trace.frames)


def test_intent_rate_120hz() -> None:
    """Drag-phase move events are spaced at about 1/120 s."""
    trace = make_drag_trace()
    drag_times = [
        event.t
        for event in trace.intent
        if event.phase.value == "drag" and event.kind.value == "move"
    ]
    deltas = np.diff(drag_times)
    np.testing.assert_allclose(np.median(deltas), 1.0 / 120.0, atol=1e-9)


def test_observation_follows_intent_with_lag() -> None:
    """Cross-correlation recovers the injected 33 ms observation lag."""
    trace = make_drag_trace(lag_s=0.033)
    t, h_px = trace_to_px_arrays(trace)
    c_uv = resample_intent(trace.intent, t)
    width, height = trace.meta.viewport_rect[2:]
    c_px = c_uv * np.array([width, height])
    result = estimate_lag(h_px, c_px, t, drag_axis=np.array([1.0, 0.0]))
    assert abs(result.delta_s - 0.033) <= 0.002


def test_deterministic_same_seed() -> None:
    """The same seed produces identical serialized traces."""
    first = make_drag_trace(seed=7)
    second = make_drag_trace(seed=7)
    assert first.model_dump_json() == second.model_dump_json()


def test_other_handles_static() -> None:
    """Other handles remain static within the injected noise."""
    trace = make_drag_trace(n_other_handles=3, seed=3)
    for index in range(3):
        _, points = trace_to_px_arrays(trace, f"other_{index}")
        assert np.nanstd(points, axis=0).max() < 4.0
        assert np.nanmax(np.linalg.norm(points - points.mean(axis=0), axis=1)) < 5.0


def test_target_identity_is_exported() -> None:
    """Tests can refer to the target handle by the exported constant."""
    trace = make_drag_trace(n_other_handles=1)
    ids = {observation.id for observation in trace.observations[0].observations}
    assert TARGET_HANDLE_ID in ids


def test_make_calibration_valid_bundle() -> None:
    """The analytic calibration bundle is valid and has a 32x32 sigma map."""
    bundle = make_calibration((1280, 720), 100.0, perspective=True)
    face = bundle.faces[0]
    assert face.validity == "full"
    assert len(face.sigma_map.grid) == 32
    assert len(face.edges_1d) == 1
    assert face.condition_number < 100.0
