"""Input capability probe: five-step repeatability evaluation (pure)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

SIGMA_FACTOR = 3.0
MAX_REPEAT_DIFFERENCE = 0.20
REQUIRED_STEPS = (3, 5)


class ProbeStep(BaseModel):
    """Result of one probe step."""

    step: int
    name: str
    displacement_px: float | None
    repeat_displacement_px: float | None = None
    sigma_px: float | None = None
    status: Literal["pass", "fail", "skip"]
    detail: str = ""


class ProbeReport(BaseModel):
    """Complete input capability probe report."""

    path: str
    clock_domain: str
    event_rate_hz: float
    merge_behavior: dict[str, Any] = Field(default_factory=dict)
    steps: list[ProbeStep]
    passed: bool


def evaluate_probe(
    steps_data: list[dict[str, Any]],
    sigma_px: float = 0.5,
    clock_domain: str = "os_monotonic",
    event_rate_hz: float = 120.0,
    path: str = "unknown",
    merge_behavior: dict[str, Any] | None = None,
) -> ProbeReport:
    """Evaluate the five probe steps without performing any IO."""
    by_step = {int(item.get("step", 0)): item for item in steps_data}
    steps: list[ProbeStep] = []
    for step in range(1, 6):
        data = by_step.get(step, {})
        name = str(data.get("name", f"step_{step}"))
        displacement = data.get("displacement_px")
        repeat = data.get("repeat_displacement_px")
        step_sigma = float(data.get("sigma_px", sigma_px))
        if step not in REQUIRED_STEPS:
            steps.append(
                ProbeStep(
                    step=step,
                    name=name,
                    displacement_px=None if displacement is None else float(displacement),
                    repeat_displacement_px=None if repeat is None else float(repeat),
                    sigma_px=step_sigma,
                    status="pass" if data else "skip",
                    detail="informational",
                )
            )
            continue
        if displacement is None or repeat is None:
            steps.append(
                ProbeStep(
                    step=step,
                    name=name,
                    displacement_px=None if displacement is None else float(displacement),
                    repeat_displacement_px=None if repeat is None else float(repeat),
                    sigma_px=step_sigma,
                    status="fail",
                    detail="missing_displacement",
                )
            )
            continue
        displacement = float(displacement)
        repeat = float(repeat)
        moved = displacement > SIGMA_FACTOR * step_sigma and repeat > SIGMA_FACTOR * step_sigma
        scale = max(abs(displacement), abs(repeat), 1e-12)
        reproducible = abs(displacement - repeat) / scale < MAX_REPEAT_DIFFERENCE
        if not moved:
            detail = "no_displacement"
        elif not reproducible:
            detail = "irreproducible"
        else:
            detail = "ok"
        steps.append(
            ProbeStep(
                step=step,
                name=name,
                displacement_px=displacement,
                repeat_displacement_px=repeat,
                sigma_px=step_sigma,
                status="pass" if moved and reproducible else "fail",
                detail=detail,
            )
        )
    return ProbeReport(
        path=path,
        clock_domain=clock_domain,
        event_rate_hz=event_rate_hz,
        merge_behavior=merge_behavior or {},
        steps=steps,
        passed=all(
            step.status == "pass" for step in steps if step.step in REQUIRED_STEPS
        ),
    )
