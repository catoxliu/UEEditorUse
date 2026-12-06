"""Synthetic trace generation and fault injection for tests and selftest."""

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
from vir.testing.synthetic import (
    TARGET_HANDLE_ID,
    make_calibration,
    make_drag_trace,
    trace_to_px_arrays,
)

__all__ = [
    "cross_axis",
    "delay_handle",
    "move_other",
    "quantize_snap",
    "rebound_tail",
    "scale_response",
    "shift_handle",
    "spike_frame",
    "TARGET_HANDLE_ID",
    "make_calibration",
    "make_drag_trace",
    "trace_to_px_arrays",
]
