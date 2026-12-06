"""Self-test: measure fault detection rates over many synthetic seeds."""

from __future__ import annotations

from collections.abc import Callable

from pydantic import BaseModel

from vir.assertions.engine import evaluate_trace
from vir.contracts.observation import HandleClass
from vir.contracts.project import HandleSpec
from vir.contracts.results import Status
from vir.contracts.trace import Trace
from vir.testing.faults import (
    cross_axis,
    delay_handle,
    move_other,
    rebound_tail,
    scale_response,
    shift_handle,
    spike_frame,
)
from vir.testing.synthetic import TARGET_HANDLE_ID, make_calibration, make_drag_trace
from vir.tolerance.sigma import SigmaInputs

FaultFn = Callable[[Trace, float], Trace]


class SelftestRow(BaseModel):
    """Detection statistics for one (fault, predicate) pair."""

    fault: str
    predicate: str
    delta: float
    detect_rate_full: float
    detect_rate_third: float
    ok: bool


class SelftestReport(BaseModel):
    """Complete self-test report, JSON serializable."""

    seeds: int
    rows: list[SelftestRow]
    ok: bool


def _spec() -> HandleSpec:
    return HandleSpec(
        handle_id=TARGET_HANDLE_ID,
        face_id="wall_front",
        handle_class=HandleClass.world_space,
        drag_axis_world=(1.0, 0.0),
        limit_min_m=0.5,
        limit_max_m=3.5,
        delta_spec_m=4.0,
        delta_spec_px=10.0,
        snap_step_m=None,
        expected_screen_size_m=0.4,
        label="wall handle",
        priority="P0",
    )


def _rows() -> list[tuple[str, str, float, FaultFn]]:
    return [
        ("shift_handle_5px", "A3", 5.0, lambda trace, d: shift_handle(trace, TARGET_HANDLE_ID, d)),
        (
            "scale_response_0.95",
            "A4",
            0.05,
            lambda trace, d: scale_response(trace, TARGET_HANDLE_ID, 1.0 - d),
        ),
        (
            "delay_handle_80ms",
            "A3",
            0.080,
            lambda trace, d: delay_handle(trace, TARGET_HANDLE_ID, d),
        ),
        (
            "spike_frame_15px",
            "A5",
            15.0,
            lambda trace, d: spike_frame(trace, TARGET_HANDLE_ID, 30, d),
        ),
        (
            "spike_frame_15px",
            "A3",
            15.0,
            lambda trace, d: spike_frame(trace, TARGET_HANDLE_ID, 30, d),
        ),
        (
            "cross_axis_80mm",
            "A8",
            8.0,
            lambda trace, d: cross_axis(trace, TARGET_HANDLE_ID, d),
        ),
        (
            "move_other_8px",
            "A7",
            8.0,
            lambda trace, d: move_other(trace, "other_0", d),
        ),
        (
            "rebound_tail_5px_s",
            "A13",
            5.0,
            lambda trace, d: rebound_tail(trace, TARGET_HANDLE_ID, d),
        ),
    ]


def run_selftest(seeds: int = 30, faults: list[str] | None = None) -> SelftestReport:
    """Run fault-injection self-tests and return per-row detection rates."""
    if seeds <= 0:
        raise ValueError("seeds must be positive")
    calib = make_calibration((1280, 720), 100.0, perspective=False)
    spec = _spec()
    sigma = SigmaInputs()
    selected = _rows()
    if faults is not None:
        wanted = set(faults)
        selected = [row for row in selected if row[0] in wanted]
        missing = wanted - {row[0] for row in selected}
        if missing:
            raise ValueError(f"unknown faults: {sorted(missing)}")

    results: list[SelftestRow] = []
    for fault_name, predicate, delta, fault in selected:
        full_hits = 0
        third_hits = 0
        for seed in range(seeds):
            base = make_drag_trace(seed=seed)
            full_trace = fault(base, delta)
            third_trace = fault(base, delta / 3.0)
            full = evaluate_trace(full_trace, spec, calib, sigma, [predicate])
            third = evaluate_trace(third_trace, spec, calib, sigma, [predicate])
            full_hits += int(full.predicates[0].status is Status.FAIL)
            third_hits += int(third.predicates[0].status is Status.FAIL)
        rate_full = full_hits / seeds
        rate_third = third_hits / seeds
        results.append(
            SelftestRow(
                fault=fault_name,
                predicate=predicate,
                delta=delta,
                detect_rate_full=rate_full,
                detect_rate_third=rate_third,
                ok=rate_full >= 0.90 and rate_third <= 0.10,
            )
        )
    return SelftestReport(
        seeds=seeds,
        rows=results,
        ok=all(row.ok for row in results),
    )
