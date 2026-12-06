"""Pure evaluation engine: trace -> derived tolerances -> predicates -> verdict."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from vir.assertions import PredicateContext, observation_px, phase_frames
from vir.assertions.a01_engaged import evaluate as a01
from vir.assertions.a02_not_engaged import evaluate as a02
from vir.assertions.a03_tracks_cursor import evaluate as a03
from vir.assertions.a04_delta_slope import evaluate as a04
from vir.assertions.a05_continuity import evaluate as a05
from vir.assertions.a06_monotone import evaluate as a06
from vir.assertions.a07_isolated import evaluate as a07
from vir.assertions.a08_axis_locked import evaluate as a08
from vir.assertions.a09_clamped import evaluate as a09
from vir.assertions.a10_metric_delta import evaluate as a10
from vir.assertions.a11_perspective_size import evaluate as a11
from vir.assertions.a12_appearance_change import evaluate as a12
from vir.assertions.a13_settled import evaluate as a13
from vir.contracts.calibration import CalibrationBundle, FaceCalibrationData
from vir.contracts.observation import HandleState
from vir.contracts.project import HandleSpec
from vir.contracts.results import (
    CaseResult,
    CaseVerdict,
    DegradationRecord,
    PredicateResult,
    Status,
)
from vir.contracts.trace import Trace
from vir.errors import DegradedCapability
from vir.geometry.face import FaceCalibration
from vir.tolerance.derive import ToleranceContext, ToleranceRow, derive_tolerances
from vir.tolerance.sigma import SigmaInputs
from vir.tolerance.verdict import aggregate

Evaluator = Callable[
    [Trace, HandleSpec, ToleranceRow, Any, PredicateContext], PredicateResult
]

_EVALUATORS: dict[str, Evaluator] = {
    "A1": a01,
    "A2": a02,
    "A3": a03,
    "A4": a04,
    "A5": a05,
    "A6": a06,
    "A7": a07,
    "A8": a08,
    "A9": a09,
    "A10": a10,
    "A11": a11,
    "A12": a12,
    "A13": a13,
}


def _face_for(
    calib: CalibrationBundle | FaceCalibrationData | FaceCalibration | None,
    spec: HandleSpec,
    trace: Trace,
    degradations: list[DegradationRecord],
) -> FaceCalibrationData | FaceCalibration | None:
    if calib is None:
        return None
    if isinstance(calib, FaceCalibration):
        face = calib
    elif isinstance(calib, FaceCalibrationData):
        face = FaceCalibration.from_data(calib)
    else:
        candidates = [item for item in calib.faces if item.face_id == spec.face_id]
        if not candidates:
            candidates = calib.faces
        if not candidates:
            return None
        face = FaceCalibration.from_data(candidates[0])
    expected = tuple(face.data.viewport_size)
    actual = tuple(trace.meta.viewport_rect[2:])
    if expected != actual:
        degradations.append(
            DegradationRecord(
                code="calibration_viewport_mismatch",
                detail=f"calibration viewport {expected} != trace viewport {actual}",
            )
        )
        return None
    return face


def _median_hover_px(
    trace: Trace, spec: HandleSpec, viewport: tuple[int, int]
) -> np.ndarray | None:
    points = []
    for frame in phase_frames(trace, "hover"):
        if frame.t >= trace.phases.press_t:
            continue
        match = next(
            (observation for observation in frame.observations if observation.id == spec.handle_id),
            None,
        )
        if match is None or match.state is HandleState.missing:
            continue
        point = observation_px(match, viewport)
        if point is not None:
            points.append(point)
    if not points:
        return None
    return np.median(np.asarray(points, dtype=np.float64), axis=0)


def _bbox_stats(
    trace: Trace, spec: HandleSpec, viewport: tuple[int, int]
) -> tuple[float | None, int]:
    sizes: list[float] = []
    areas: list[float] = []
    for frame in phase_frames(trace, "hover"):
        if frame.t >= trace.phases.press_t:
            continue
        match = next(
            (observation for observation in frame.observations if observation.id == spec.handle_id),
            None,
        )
        if match is None or match.bbox is None:
            continue
        x0, y0, x1, y1 = match.bbox
        width_px = (x1 - x0) * viewport[0]
        height_px = (y1 - y0) * viewport[1]
        sizes.append(max(width_px, height_px))
        areas.append(width_px * height_px)
    if not sizes:
        return None, 0
    return float(np.median(sizes)), int(round(float(np.median(areas))))


def _travel_and_speed(trace: Trace, viewport: tuple[int, int]) -> tuple[float, float]:
    drag_start, drag_end = trace.phases.drag
    duration = max(drag_end - drag_start, 1e-9)
    points = [
        np.array([event.x * viewport[0], event.y * viewport[1]])
        for event in trace.intent
        if drag_start <= event.t <= drag_end
    ]
    if len(points) < 2:
        return 0.0, 0.0
    travel = float(np.linalg.norm(points[-1] - points[0]))
    return travel, travel / duration


def _other_count(trace: Trace, spec: HandleSpec) -> int:
    ids = {
        observation.id
        for frame in phase_frames(trace, "drag")
        for observation in frame.observations
        if observation.id != spec.handle_id
    }
    return len(ids)


def evaluate_trace(
    trace: Trace,
    spec: HandleSpec,
    calib: CalibrationBundle | FaceCalibrationData | FaceCalibration | None,
    sigma: SigmaInputs,
    case_predicates: list[str],
    noise_floor: Any = None,
    baseline_crops: dict | None = None,
) -> CaseResult:
    """Evaluate a trace offline; assertions consume only contracts and geometry."""
    viewport = (int(trace.meta.viewport_rect[2]), int(trace.meta.viewport_rect[3]))
    degradations = list(trace.degradations)
    face = _face_for(calib, spec, trace, degradations)
    handle_px = _median_hover_px(trace, spec, viewport)
    if handle_px is None:
        handle_px = np.array([viewport[0] / 2.0, viewport[1] / 2.0])
    travel_px, mean_speed = _travel_and_speed(trace, viewport)
    l_obs, a12_n = _bbox_stats(trace, spec, viewport)
    drag_frames = sum(
        1
        for frame in phase_frames(trace, "drag")
        if any(
            observation.id == spec.handle_id for observation in frame.observations
        )
    )
    p0 = float(getattr(noise_floor, "p0", 0.0)) if noise_floor is not None else 0.0

    context = ToleranceContext(
        handle_uv_px=(float(handle_px[0]), float(handle_px[1])),
        viewport_size=viewport,
        other_handle_count=_other_count(trace, spec),
        drag_frame_count=drag_frames,
        hover_baseline_p0=p0,
        travel_px=travel_px,
        mean_speed_px_s=mean_speed,
        l_obs_px=l_obs,
        a12_n_px=a12_n if a12_n > 0 else None,
    )
    rows = derive_tolerances(spec, face, sigma, context)
    predicate_context = PredicateContext(
        viewport_size=viewport,
        sigma_inputs=sigma,
        noise_floor=noise_floor,
        baseline_crops=baseline_crops or {},
    )

    results: list[PredicateResult] = []
    for predicate in case_predicates:
        evaluator = _EVALUATORS.get(predicate)
        if evaluator is None:
            raise ValueError(f"unknown predicate {predicate!r}")
        row = rows[predicate]
        try:
            result = evaluator(trace, spec, row, face, predicate_context)
        except DegradedCapability as exc:
            degradations.append(DegradationRecord(code=exc.code, detail=exc.detail))
            result = PredicateResult(
                predicate=predicate,
                status=Status.SKIPPED,
                value=0.0,
                tau=row.tau,
                mdr=row.mdr,
                sigma=row.sigma_value,
                feasible=False,
                reason=exc.code,
            )
        results.append(result)

    verdict = aggregate(results)
    delta_ms: float | None = None
    a3_result = next((result for result in results if result.predicate == "A3"), None)
    if a3_result is not None and isinstance(a3_result.value, dict):
        delta_ms = float(a3_result.value.get("delta_ms", 0.0))
    return CaseResult(
        case_id=trace.meta.case_id,
        verdict=verdict,
        predicates=results,
        degradations=degradations,
        delta_ms=delta_ms,
        artifacts_dir=None,
    )


def case_verdict_from_statuses(statuses: list[Status]) -> CaseVerdict:
    """Small helper used by callers that only have statuses."""
    if Status.FAIL in statuses:
        return CaseVerdict.FAIL
    if Status.WATCH in statuses:
        return CaseVerdict.WATCH
    return CaseVerdict.PASS
