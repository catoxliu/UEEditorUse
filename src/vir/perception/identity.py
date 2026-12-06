"""Hungarian identity assignment with appearance-aware cost."""

from __future__ import annotations

import math

import numpy as np
from scipy.optimize import linear_sum_assignment

from vir.contracts.observation import HandleClass, HandleState, Observation
from vir.perception import Detection
from vir.perception.hash import hash_distance

MAX_MATCH_DISTANCE_PX = 50.0
HASH_WEIGHT = 20.0
REJECT_COST = 1e9


def _prev_px(observation: Observation, viewport_size: tuple[int, int]) -> tuple[float, float]:
    if observation.uv is None:
        return (float("nan"), float("nan"))
    return (observation.uv[0] * viewport_size[0], observation.uv[1] * viewport_size[1])


def _next_id(existing: set[str]) -> str:
    index = 0
    while f"h{index}" in existing:
        index += 1
    return f"h{index}"


def assign_ids(
    prev: list[Observation],
    dets: list[Detection],
    viewport_size: tuple[int, int] = (1280, 720),
) -> list[Observation]:
    """Match detections to previous observations, preserving ids and placeholders."""
    if not dets:
        result: list[Observation] = []
        for observation in prev:
            missing = observation.model_copy(deep=True)
            missing.state = HandleState.missing
            missing.uv = None
            missing.bbox = None
            missing.appearance = None
            missing.confidence = 0.0
            result.append(missing)
        return result

    width, height = viewport_size
    costs = np.full((len(prev), len(dets)), REJECT_COST, dtype=np.float64)
    for i, observation in enumerate(prev):
        if observation.uv is None:
            continue
        prev_x, prev_y = _prev_px(observation, viewport_size)
        for j, detection in enumerate(dets):
            distance = math.hypot(prev_x - detection.uv_px[0], prev_y - detection.uv_px[1])
            if distance > MAX_MATCH_DISTANCE_PX:
                continue
            appearance_cost = 0.0
            if observation.appearance and detection.appearance:
                appearance_cost = HASH_WEIGHT * hash_distance(
                    observation.appearance, detection.appearance
                )
            costs[i, j] = distance + appearance_cost

    matched_prev: set[int] = set()
    matched_det: set[int] = set()
    assignments: dict[int, int] = {}
    if prev and dets:
        rows, columns = linear_sum_assignment(costs)
        for row, column in zip(rows, columns, strict=True):
            if costs[row, column] >= REJECT_COST:
                continue
            assignments[int(row)] = int(column)
            matched_prev.add(int(row))
            matched_det.add(int(column))

    result: list[Observation] = []
    for prev_index, det_index in assignments.items():
        original = prev[prev_index]
        detection = dets[det_index]
        x0, y0, x1, y1 = detection.bbox_px
        state = original.state if original.state is not HandleState.missing else HandleState.default
        result.append(
            Observation(
                id=original.id,
                uv=(detection.uv_px[0] / width, detection.uv_px[1] / height),
                confidence=detection.confidence,
                bbox=(x0 / width, y0 / height, x1 / width, y1 / height),
                handle_class=original.handle_class,
                state=state,
                appearance=detection.appearance or original.appearance,
            )
        )

    for index, observation in enumerate(prev):
        if index in matched_prev:
            continue
        missing = observation.model_copy(deep=True)
        missing.state = HandleState.missing
        missing.uv = None
        missing.bbox = None
        missing.appearance = None
        missing.confidence = 0.0
        result.append(missing)

    existing = {observation.id for observation in prev}
    for index, detection in enumerate(dets):
        if index in matched_det:
            continue
        new_id = _next_id(existing)
        existing.add(new_id)
        x0, y0, x1, y1 = detection.bbox_px
        result.append(
            Observation(
                id=new_id,
                uv=(detection.uv_px[0] / width, detection.uv_px[1] / height),
                confidence=detection.confidence,
                bbox=(x0 / width, y0 / height, x1 / width, y1 / height),
                handle_class=HandleClass.screen_space,
                state=HandleState.default,
                appearance=detection.appearance,
            )
        )
    return result
