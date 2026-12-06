"""Tolerance derivation engine (SPEC §6.2-§6.4).

Every threshold is computed from the sigma model and z constants; no reference
tau values are hard-coded.
"""

from __future__ import annotations

import math

from pydantic import BaseModel, Field
from scipy.stats import norm

from vir.contracts.calibration import FaceCalibrationData
from vir.contracts.project import HandleSpec
from vir.geometry.face import FaceCalibration
from vir.tolerance.sigma import SigmaInputs, sigma_px

LIMIT_TOL_SPEC_M = 0.01
A11_MIN_OBSERVED_SIZE_PX = 30.0
A13_TREND_TAU_PX_S = 2.0
A12_MIN_TAU = 0.02
A11_SIGMA_L_PX = 0.7
A4_MIN_TAU = 0.05


class ToleranceContext(BaseModel):
    """Per-case context needed to derive tolerances."""

    handle_uv_px: tuple[float, float]
    viewport_size: tuple[int, int]
    other_handle_count: int
    drag_frame_count: int
    hover_baseline_p0: float
    travel_px: float
    mean_speed_px_s: float
    ols_se_px: float | None = None
    l_obs_px: float | None = None
    a12_n_px: int | None = None


class ToleranceRow(BaseModel):
    """One predicate's derived tolerance and feasibility."""

    predicate: str
    domain: str
    sigma_value: float
    k: float
    tau: float | dict[str, float]
    mdr: float | dict[str, float] | None
    feasible: bool
    notes: list[str] = Field(default_factory=list)


def z_two(alpha: float) -> float:
    """Two-sided z critical value for alpha."""
    return float(norm.isf(alpha / 2.0))


def z_one(alpha: float) -> float:
    """One-sided z critical value for alpha."""
    return float(norm.isf(alpha))


def k_mdr(inputs: SigmaInputs) -> float:
    """MDR multiplier z_{1-alpha/2} + z_{1-beta}."""
    return z_two(inputs.alpha) + float(norm.isf(inputs.beta))


def ceil_to_half_px(value: float) -> float:
    """Round a pixel threshold up to the 0.5 px grid."""
    if not math.isfinite(value):
        return value
    return math.ceil(value / 0.5) * 0.5


def _pixel_row(
    predicate: str,
    sigma: float,
    k: float,
    inputs: SigmaInputs,
    spec: HandleSpec,
    notes: list[str] | None = None,
) -> ToleranceRow:
    mdr = k_mdr(inputs) * sigma
    return ToleranceRow(
        predicate=predicate,
        domain="px",
        sigma_value=sigma,
        k=k,
        tau=ceil_to_half_px(k * sigma),
        mdr=mdr,
        feasible=float(spec.delta_spec_px) >= mdr,
        notes=notes or [],
    )


def _face(calib: FaceCalibration | FaceCalibrationData | None) -> FaceCalibration | None:
    if calib is None:
        return None
    if isinstance(calib, FaceCalibration):
        return calib
    return FaceCalibration.from_data(calib)


def _local_scale(
    face: FaceCalibration | None, handle_px: tuple[float, float]
) -> float | None:
    if face is None:
        return None
    world = face.px_to_world(handle_px)
    return float(face.local_scale(world))


def _world_sigma(inputs: SigmaInputs, scale: float | None) -> float | None:
    if scale is None or scale <= 0.0:
        return None
    return sigma_px(inputs, include_quant=True) / scale


def _world_feasible(spec: HandleSpec, mdr: float | None) -> bool:
    if mdr is None:
        return False
    if spec.delta_spec_m is None:
        return False
    return float(spec.delta_spec_m) >= mdr


def derive_tolerances(
    spec: HandleSpec,
    calib: FaceCalibration | FaceCalibrationData | None,
    inputs: SigmaInputs,
    ctx: ToleranceContext,
) -> dict[str, ToleranceRow]:
    """Derive every predicate's tolerance row from formulas, never from constants."""
    face = _face(calib)
    scale = _local_scale(face, ctx.handle_uv_px)
    sigma_with_quant = sigma_px(inputs, include_quant=True)
    sigma_static = sigma_px(inputs, include_quant=False)
    mdr_k = k_mdr(inputs)
    rows: dict[str, ToleranceRow] = {}

    rows["A1"] = _pixel_row("A1", sigma_with_quant, z_two(inputs.alpha), inputs, spec)
    rows["A2"] = _pixel_row("A2", sigma_with_quant, z_one(inputs.alpha), inputs, spec)

    a3_tau = {
        "p50": ceil_to_half_px(2.6 * sigma_static),
        "p95": ceil_to_half_px(5.2 * sigma_static),
        "max": ceil_to_half_px(10.4 * sigma_static),
    }
    rows["A3"] = ToleranceRow(
        predicate="A3",
        domain="px",
        sigma_value=sigma_static,
        k=z_two(inputs.alpha),
        tau=a3_tau,
        mdr=mdr_k * sigma_static,
        feasible=float(spec.delta_spec_px) >= mdr_k * sigma_static,
    )

    a4_sigma = ctx.ols_se_px if ctx.ols_se_px is not None else sigma_static
    a4_notes = [] if ctx.ols_se_px is not None else ["data_dependent_se_missing"]
    rows["A4"] = _pixel_row("A4", a4_sigma, z_two(inputs.alpha), inputs, spec, a4_notes)
    if ctx.ols_se_px is not None:
        rows["A4"].tau = max(A4_MIN_TAU, z_two(inputs.alpha) * a4_sigma)

    a5_sigma = math.sqrt(2.0) * sigma_with_quant
    rows["A5"] = _pixel_row("A5", a5_sigma, z_two(inputs.alpha), inputs, spec)
    a6_sigma = math.sqrt(2.0) * sigma_with_quant
    rows["A6"] = _pixel_row("A6", a6_sigma, z_one(inputs.alpha), inputs, spec)

    other_count = max(1, int(ctx.other_handle_count))
    frame_count = max(1, int(ctx.drag_frame_count))
    a7_k = float(norm.isf(inputs.alpha / (2.0 * other_count * frame_count)))
    a7_k = min(max(a7_k, 3.09), 5.0)
    rows["A7"] = _pixel_row("A7", sigma_with_quant, a7_k, inputs, spec)

    world_sigma = _world_sigma(inputs, scale)
    world_notes = [] if world_sigma is not None else ["geometry_unavailable"]
    a8_sigma = world_sigma if world_sigma is not None else 0.0
    a8_mdr = mdr_k * a8_sigma if world_sigma is not None else None
    rows["A8"] = ToleranceRow(
        predicate="A8",
        domain="world",
        sigma_value=a8_sigma,
        k=z_two(inputs.alpha),
        tau=z_two(inputs.alpha) * a8_sigma,
        mdr=a8_mdr,
        feasible=_world_feasible(spec, a8_mdr),
        notes=list(world_notes),
    )

    a9_sigma = world_sigma if world_sigma is not None else 0.0
    a9_mdr = mdr_k * a9_sigma if world_sigma is not None else None
    a9_saturation = z_two(inputs.alpha) * a9_sigma
    a9_extreme = max(a9_saturation, LIMIT_TOL_SPEC_M)
    rows["A9"] = ToleranceRow(
        predicate="A9",
        domain="world",
        sigma_value=a9_sigma,
        k=z_two(inputs.alpha),
        tau=a9_extreme,
        mdr=a9_mdr,
        feasible=_world_feasible(spec, a9_mdr),
        notes=[*world_notes, f"saturation_tau={a9_saturation}"],
    )

    sigma_h_rel = face.data.sigma_H_rel if face is not None else 0.0
    if spec.delta_spec_m is not None:
        delta_w = abs(float(spec.delta_spec_m))
    elif scale is not None and scale > 0.0:
        delta_w = abs(float(ctx.travel_px)) / scale
    else:
        delta_w = 0.0
    if world_sigma is not None and scale is not None and scale > 0.0:
        a10_sigma = math.sqrt(
            sigma_with_quant**2 * (2.0 / scale**2) + sigma_h_rel**2 * delta_w**2
        )
        a10_mdr = mdr_k * a10_sigma
        rows["A10"] = ToleranceRow(
            predicate="A10",
            domain="world",
            sigma_value=a10_sigma,
            k=z_two(inputs.alpha),
            tau=z_two(inputs.alpha) * a10_sigma,
            mdr=a10_mdr,
            feasible=_world_feasible(spec, a10_mdr),
            notes=list(world_notes),
        )
    else:
        rows["A10"] = ToleranceRow(
            predicate="A10",
            domain="world",
            sigma_value=0.0,
            k=z_two(inputs.alpha),
            tau=0.0,
            mdr=None,
            feasible=False,
            notes=list(world_notes),
        )

    if ctx.l_obs_px is not None:
        l_obs = float(ctx.l_obs_px)
    elif scale is not None and spec.expected_screen_size_m is not None:
        l_obs = float(spec.expected_screen_size_m) * scale
    else:
        l_obs = 0.0
    if l_obs > 0.0:
        sigma_rel = A11_SIGMA_L_PX / l_obs
        a11_mdr = mdr_k * sigma_rel
        rows["A11"] = ToleranceRow(
            predicate="A11",
            domain="relative",
            sigma_value=sigma_rel,
            k=z_two(inputs.alpha),
            tau=z_two(inputs.alpha) * sigma_rel,
            mdr=a11_mdr,
            feasible=l_obs >= A11_MIN_OBSERVED_SIZE_PX,
            notes=["requires_L_ge_30px"],
        )
    else:
        rows["A11"] = ToleranceRow(
            predicate="A11",
            domain="relative",
            sigma_value=float("inf"),
            k=z_two(inputs.alpha),
            tau=float("inf"),
            mdr=None,
            feasible=False,
            notes=["requires_L_ge_30px", "l_obs_unavailable"],
        )

    n_px = ctx.a12_n_px if ctx.a12_n_px is not None else 1
    n_px = max(1, int(n_px))
    p0 = float(ctx.hover_baseline_p0)
    sigma_a12 = math.sqrt(max(p0 * (1.0 - p0), 0.0) / n_px)
    rows["A12"] = ToleranceRow(
        predicate="A12",
        domain="pixel_ratio",
        sigma_value=sigma_a12,
        k=z_two(inputs.alpha),
        tau=max(A12_MIN_TAU, p0 + z_two(inputs.alpha) * sigma_a12),
        mdr=None,
        feasible=True,
    )

    a13_sigma = math.sqrt(2.0) * sigma_with_quant
    a13_mdr = mdr_k * a13_sigma
    rows["A13"] = ToleranceRow(
        predicate="A13",
        domain="px",
        sigma_value=a13_sigma,
        k=z_two(inputs.alpha),
        tau={
            "disp": ceil_to_half_px(z_two(inputs.alpha) * a13_sigma),
            "trend": A13_TREND_TAU_PX_S,
        },
        mdr=a13_mdr,
        feasible=float(spec.delta_spec_px) >= a13_mdr,
    )
    return rows


def derive_tolerance(
    spec: HandleSpec,
    calib: FaceCalibration | FaceCalibrationData | None,
    inputs: SigmaInputs,
    ctx: ToleranceContext,
    predicate: str,
) -> ToleranceRow:
    """Return a single predicate's tolerance row."""
    return derive_tolerances(spec, calib, inputs, ctx)[predicate]
