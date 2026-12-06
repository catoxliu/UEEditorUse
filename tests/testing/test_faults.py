"""Acceptance tests for fault injection transforms."""

import numpy as np
import pytest

from vir.testing.faults import (
    cross_axis,
    delay_handle,
    move_other,
    quantize_snap,
    rebound_tail,
    scale_response,
    shift_handle,
    spike_frame,
)
from vir.testing.synthetic import TARGET_HANDLE_ID, make_drag_trace, trace_to_px_arrays


def _trace():
    return make_drag_trace(
        seed=0, sigma_det=0.0, sigma_trk=0.0, sigma_rnd=0.0, n_other_handles=2
    )


def _phase_points(trace, handle_id, phase):
    start, end = getattr(trace.phases, phase)
    width, height = trace.meta.viewport_rect[2:]
    points = []
    for frame in trace.observations:
        if not (start <= frame.t <= end):
            continue
        for observation in frame.observations:
            if observation.id == handle_id and observation.uv is not None:
                points.append((observation.uv[0] * width, observation.uv[1] * height))
    return np.asarray(points)


def test_shift_exact_amplitude() -> None:
    """Every drag-phase observation moves by exactly (dx, dy)."""
    trace = _trace()
    before = _phase_points(trace, TARGET_HANDLE_ID, "drag")
    after = _phase_points(shift_handle(trace, TARGET_HANDLE_ID, 5.0, 3.0), TARGET_HANDLE_ID, "drag")
    np.testing.assert_allclose(
        after - before, np.tile([5.0, 3.0], (len(before), 1)), atol=1e-9
    )


def test_scale_keeps_start_fixed() -> None:
    """Scaling displacement around the drag start leaves the start fixed."""
    trace = _trace()
    before = _phase_points(trace, TARGET_HANDLE_ID, "drag")
    after = _phase_points(scale_response(trace, TARGET_HANDLE_ID, 0.95), TARGET_HANDLE_ID, "drag")
    np.testing.assert_allclose(after[0], before[0], atol=1e-9)
    np.testing.assert_allclose(after[-1] - after[0], 0.95 * (before[-1] - before[0]), atol=1e-9)


def test_delay_shifts_history() -> None:
    """A delayed observation equals the earlier position history."""
    trace = _trace()
    delayed = delay_handle(trace, TARGET_HANDLE_ID, 0.05)
    t_old, old = trace_to_px_arrays(trace)
    t_new, new = trace_to_px_arrays(delayed)
    expected_x = np.interp(t_new - 0.05, t_old, old[:, 0])
    np.testing.assert_allclose(new[:, 0], expected_x, atol=1e-9)


def test_spike_single_frame() -> None:
    """Only the requested frame index is displaced."""
    trace = _trace()
    before = _phase_points(trace, TARGET_HANDLE_ID, "drag")
    frame_index = next(
        frame.frame_index for frame in trace.observations if frame.frame_index >= 30
    )
    spiked = spike_frame(trace, TARGET_HANDLE_ID, frame_index, 15.0)
    t, after = trace_to_px_arrays(spiked)
    _, before_points = trace_to_px_arrays(trace)
    moved = np.linalg.norm(after - before_points, axis=1)
    assert moved.max() == pytest.approx(15.0)
    assert np.count_nonzero(moved > 1e-9) == 1
    assert before.shape[0] > 0


def test_cross_axis_exact() -> None:
    """Cross-axis injection only changes the perpendicular component."""
    trace = _trace()
    before = _phase_points(trace, TARGET_HANDLE_ID, "drag")
    after = _phase_points(cross_axis(trace, TARGET_HANDLE_ID, 20.0), TARGET_HANDLE_ID, "drag")
    np.testing.assert_allclose(after - before, np.tile([0.0, 20.0], (len(before), 1)), atol=1e-9)


def test_move_other_exact() -> None:
    """Another handle can be moved independently during drag."""
    trace = _trace()
    before = _phase_points(trace, "other_0", "drag")
    after = _phase_points(move_other(trace, "other_0", 8.0), "other_0", "drag")
    np.testing.assert_allclose(after - before, np.tile([8.0, 0.0], (len(before), 1)), atol=1e-9)


def test_rebound_tail_linear() -> None:
    """Settle positions slide back linearly at the requested rate."""
    trace = _trace()
    before = _phase_points(trace, TARGET_HANDLE_ID, "settle")
    after = _phase_points(rebound_tail(trace, TARGET_HANDLE_ID, 5.0), TARGET_HANDLE_ID, "settle")
    elapsed = np.arange(len(before)) / 60.0
    np.testing.assert_allclose(after[:, 0], before[0, 0] - 5.0 * elapsed, atol=1e-6)
    np.testing.assert_allclose(after[:, 1], before[0, 1], atol=1e-9)


def test_quantize_snap_grid() -> None:
    """Snapped observations lie on the requested pixel grid."""
    trace = _trace()
    snapped = quantize_snap(trace, TARGET_HANDLE_ID, 10.0)
    _, points = trace_to_px_arrays(snapped)
    residual = np.abs(points / 10.0 - np.round(points / 10.0))
    assert residual.max() < 1e-9


def test_original_trace_untouched() -> None:
    """Every transform leaves the input trace byte-identical."""
    trace = _trace()
    before = trace.model_dump_json()
    shift_handle(trace, TARGET_HANDLE_ID, 5.0)
    scale_response(trace, TARGET_HANDLE_ID, 0.95)
    delay_handle(trace, TARGET_HANDLE_ID, 0.05)
    spike_frame(trace, TARGET_HANDLE_ID, 30, 15.0)
    cross_axis(trace, TARGET_HANDLE_ID, 20.0)
    move_other(trace, "other_0", 8.0)
    rebound_tail(trace, TARGET_HANDLE_ID, 5.0)
    quantize_snap(trace, TARGET_HANDLE_ID, 10.0)
    assert trace.model_dump_json() == before
