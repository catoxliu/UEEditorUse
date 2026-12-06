"""Calibration pipeline: locate references, solve H, run gates and build maps."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray

from vir.contracts.calibration import (
    Edge1DData,
    FaceCalibrationData,
    ReferencePoint,
    SigmaMapData,
)
from vir.contracts.project import WorldReference
from vir.contracts.results import DegradationRecord
from vir.contracts.trace import TraceMeta
from vir.errors import CalibrationError
from vir.geometry.errormap import build_sigma_map, convex_hull
from vir.geometry.gates import derive_validity, run_gates, sigma_h_rel
from vir.geometry.homography import apply_h, solve_homography
from vir.geometry.projective1d import solve_projective_1d

FloatArray = NDArray[np.float64]
LocateFn = Callable[[np.ndarray, dict], tuple[float, float]]
Hint = dict[str, Any]


def _locate(locate_fn: LocateFn, image: np.ndarray, hint: Hint) -> FloatArray:
    result = np.asarray(locate_fn(image, hint), dtype=np.float64).reshape(-1)
    if result.shape != (2,) or not np.all(np.isfinite(result)):
        raise CalibrationError(f"locate_fn returned an invalid point for {hint}")
    return result


def _hint(point: dict, role: str, label: str) -> Hint:
    return {
        "label": label,
        "world_uv": tuple(float(value) for value in point["world_uv"]),
        "role": role,
    }


def _edge_abc(
    a_world: FloatArray,
    b_world: FloatArray,
    mid_world: FloatArray,
    a_px: FloatArray,
    b_px: FloatArray,
    mid_px: FloatArray,
) -> tuple[float, float, float]:
    direction = b_world - a_world
    denominator = float(direction @ direction)
    if denominator <= 1e-18:
        raise CalibrationError("edge endpoints coincide in world space")
    t_mid = float((mid_world - a_world) @ direction / denominator)
    pixel_direction = b_px - a_px
    pixel_denominator = float(pixel_direction @ pixel_direction)
    if pixel_denominator <= 1e-18:
        raise CalibrationError("edge endpoints coincide in pixel space")

    def scalar(point: FloatArray) -> float:
        return float((point - a_px) @ pixel_direction / pixel_denominator)

    return solve_projective_1d(
        [0.0, t_mid, 1.0],
        [scalar(a_px), scalar(mid_px), scalar(b_px)],
    )


def _build_edges(
    world: WorldReference,
    image: np.ndarray,
    locate_fn: LocateFn,
) -> list[Edge1DData]:
    edges: list[Edge1DData] = []
    for edge in world.edge_definitions:
        mid = edge.get("mid")
        if mid is None:
            continue
        a_world = np.asarray(edge["a"], dtype=np.float64)
        b_world = np.asarray(edge["b"], dtype=np.float64)
        mid_world = np.asarray(mid, dtype=np.float64)
        edge_id = str(edge.get("edge_id", f"edge_{len(edges)}"))
        a_px = _locate(
            locate_fn,
            image,
            {"label": f"{edge_id}_a", "world_uv": tuple(a_world), "role": "holdout"},
        )
        b_px = _locate(
            locate_fn,
            image,
            {"label": f"{edge_id}_b", "world_uv": tuple(b_world), "role": "holdout"},
        )
        mid_px = _locate(
            locate_fn,
            image,
            {"label": f"{edge_id}_mid", "world_uv": tuple(mid_world), "role": "holdout"},
        )
        edges.append(
            Edge1DData(
                edge_id=edge_id,
                a_world=(float(a_world[0]), float(a_world[1])),
                b_world=(float(b_world[0]), float(b_world[1])),
                abc=_edge_abc(a_world, b_world, mid_world, a_px, b_px, mid_px),
            )
        )
    return edges


def _length_errors(
    world: WorldReference,
    image: np.ndarray,
    locate_fn: LocateFn,
    H_inv: FloatArray,
) -> list[float]:
    errors: list[float] = []
    for index, entry in enumerate(world.known_lengths):
        label = str(entry.get("label", f"length_{index}"))
        a_px = _locate(
            locate_fn,
            image,
            {"label": f"{label}_a", "world_uv": tuple(entry["a"]), "role": "holdout"},
        )
        b_px = _locate(
            locate_fn,
            image,
            {"label": f"{label}_b", "world_uv": tuple(entry["b"]), "role": "holdout"},
        )
        measured = float(np.linalg.norm(apply_h(H_inv, b_px) - apply_h(H_inv, a_px)))
        expected = float(entry["length_m"])
        if expected <= 0.0:
            raise CalibrationError(f"known length {label} must be positive")
        errors.append(abs(measured - expected) / expected)
    return errors


def build_calibration(
    world: WorldReference,
    image: np.ndarray,
    locate_fn: LocateFn,
    viewport_size: tuple[int, int],
    sigma_p: float = 0.3,
) -> FaceCalibrationData:
    """Build one face's calibration data from a reference frame and world reference."""
    if sigma_p < 0.0:
        raise ValueError("sigma_p must be non-negative")

    located: list[tuple[dict, ReferencePoint]] = []
    for index, point in enumerate(world.reference_points):
        role = point.get("role", "solve")
        if role not in ("solve", "holdout"):
            raise CalibrationError(f"invalid reference role {role!r}")
        label = str(point.get("label", f"p{index}"))
        hint = _hint(point, role, label)
        px = _locate(locate_fn, image, hint)
        located.append(
            (
                point,
                ReferencePoint(
                    label=label,
                    world_uv=(float(point["world_uv"][0]), float(point["world_uv"][1])),
                    px=(float(px[0]), float(px[1])),
                    role=role,
                ),
            )
        )

    solve = [reference for _, reference in located if reference.role == "solve"]
    holdout = [reference for _, reference in located if reference.role == "holdout"]
    if len(located) < 3:
        raise CalibrationError("calibration requires at least 3 reference points")

    all_px = np.asarray([reference.px for _, reference in located], dtype=np.float64)
    edges_1d = _build_edges(world, image, locate_fn)

    if len(solve) < 4:
        origin = all_px.min(axis=0)
        return FaceCalibrationData(
            face_id=world.face_id,
            H=np.eye(3).tolist(),
            viewport_size=viewport_size,
            reference_points=[reference for _, reference in located],
            condition_number=float("inf"),
            heldout_residual_px_max=None,
            heldout_residual_world_max_m=None,
            sigma_p=sigma_p,
            sigma_H_rel=float("inf"),
            hull_polygon_px=[tuple(map(float, point)) for point in convex_hull(all_px)],
            sigma_map=SigmaMapData(
                origin_px=(float(origin[0]), float(origin[1])),
                cell_px=(1.0, 1.0),
                grid=[[float(sigma_p)]],
            ),
            edges_1d=edges_1d,
            validity="pixel_only",
            gate_failures=["only_1d"],
        )

    solve_world = np.asarray([reference.world_uv for reference in solve], dtype=np.float64)
    solve_px = np.asarray([reference.px for reference in solve], dtype=np.float64)
    solution = solve_homography(solve_world, solve_px)
    H = solution.H
    H_inv = np.linalg.inv(H)

    px_errors: list[float] = []
    world_errors: list[float] = []
    for reference in holdout:
        world_uv = np.asarray(reference.world_uv, dtype=np.float64)
        px = np.asarray(reference.px, dtype=np.float64)
        px_residual = float(np.linalg.norm(apply_h(H, world_uv) - px))
        world_residual = float(np.linalg.norm(apply_h(H_inv, px) - world_uv))
        reference.residual_px = px_residual
        reference.residual_world_m = world_residual
        px_errors.append(px_residual)
        world_errors.append(world_residual)

    for reference in solve:
        world_uv = np.asarray(reference.world_uv, dtype=np.float64)
        px = np.asarray(reference.px, dtype=np.float64)
        reference.residual_px = float(np.linalg.norm(apply_h(H, world_uv) - px))
        reference.residual_world_m = float(np.linalg.norm(apply_h(H_inv, px) - world_uv))

    length_errors = _length_errors(world, image, locate_fn, H_inv)
    failures = run_gates(solution, px_errors, world_errors, length_errors)
    validity = derive_validity(failures)

    return FaceCalibrationData(
        face_id=world.face_id,
        H=H.tolist(),
        viewport_size=viewport_size,
        reference_points=[reference for _, reference in located],
        condition_number=solution.condition_number,
        heldout_residual_px_max=max(px_errors) if px_errors else None,
        heldout_residual_world_max_m=max(world_errors) if world_errors else None,
        sigma_p=sigma_p,
        sigma_H_rel=sigma_h_rel(world_errors, world.known_lengths),
        hull_polygon_px=[tuple(map(float, point)) for point in convex_hull(all_px)],
        sigma_map=build_sigma_map(H, all_px, sigma_p),
        edges_1d=edges_1d,
        validity=validity,
        gate_failures=failures,
    )


def check_viewport(
    calib_data: FaceCalibrationData, trace_meta: TraceMeta
) -> DegradationRecord | None:
    """Return a degradation record when calibration and trace viewports differ."""
    expected = tuple(calib_data.viewport_size)
    actual = tuple(trace_meta.viewport_rect[2:])
    if expected == actual:
        return None
    return DegradationRecord(
        code="calibration_viewport_mismatch",
        detail=f"calibration viewport {expected} != trace viewport {actual}",
    )


def world_uv_array(points: ArrayLike) -> FloatArray:
    """Coerce a sequence of world (u, v) pairs to a float64 array."""
    return np.asarray(points, dtype=np.float64)
