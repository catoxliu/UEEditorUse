"""Load and validate project JSON data (S3/S4/S5)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError

from vir.contracts.project import AppearanceKey, HandleSpec, ProjectSpec, WorldReference
from vir.errors import ContractError


class CaseSpec(BaseModel):
    """One executable case definition."""

    case_id: str
    handle_id: str
    predicates: list[str]
    travel_px: float
    speed_px_s: float
    start_hint_uv: tuple[float, float]
    boundary_behavior: Literal["clamp", "cancel", "continue"] = "clamp"
    priority: Literal["P0", "P1", "P2", "P3"] = "P1"


def _reject_placeholders(payload: object, filename: str) -> None:
    if isinstance(payload, dict):
        for key, value in payload.items():
            _reject_placeholders(value, filename)
            if isinstance(value, str) and value.strip() in ("__FILL_ME__", ""):
                if key not in ("absent_expected_in",):
                    raise ContractError(
                        f"{filename}: unfilled template placeholder at field {key!r}"
                    )
    elif isinstance(payload, list):
        for value in payload:
            _reject_placeholders(value, filename)


def _read_json(path: Path) -> object:
    if not path.exists():
        raise ContractError(f"missing project file: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ContractError(f"{path.name}: invalid JSON at {exc.pos}: {exc.msg}") from exc
    _reject_placeholders(payload, path.name)
    return payload


def _model_list(payload: object, key: str) -> list[dict]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        if isinstance(payload.get(key), list):
            return payload[key]
        return [payload]
    raise ContractError(f"expected a list or object with key {key!r}")


def _validate(model: type[BaseModel], data: object, filename: str) -> BaseModel:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        locations = ", ".join(
            ".".join(str(item) for item in error["loc"]) for error in exc.errors()
        )
        raise ContractError(f"{filename}: invalid field(s): {locations}") from exc


def load_project(directory: Path) -> ProjectSpec:
    """Load world/spec/appearance JSON into a validated ProjectSpec."""
    root = Path(directory)
    world_payload = _read_json(root / "world.json")
    spec_payload = _read_json(root / "spec.json")
    appearance_payload = _read_json(root / "appearance.json")
    world_items = _model_list(world_payload, "world")
    handle_items = _model_list(spec_payload, "handles")
    appearance_items = _model_list(appearance_payload, "appearance")
    project_id = (
        world_payload.get("project_id")
        if isinstance(world_payload, dict)
        else root.name
    )
    world = [_validate(WorldReference, item, "world.json") for item in world_items]
    handles = [_validate(HandleSpec, item, "spec.json") for item in handle_items]
    appearance = [_validate(AppearanceKey, item, "appearance.json") for item in appearance_items]
    return ProjectSpec(
        project_id=str(project_id or root.name),
        world=world,  # type: ignore[arg-type]
        handles=handles,  # type: ignore[arg-type]
        appearance=appearance,  # type: ignore[arg-type]
    )


def load_cases(directory: Path) -> list[CaseSpec]:
    """Load cases.json into validated CaseSpec models."""
    payload = _read_json(Path(directory) / "cases.json")
    return [
        _validate(CaseSpec, item, "cases.json")  # type: ignore[return-value]
        for item in _model_list(payload, "cases")
    ]
