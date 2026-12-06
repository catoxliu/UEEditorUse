"""Acceptance tests for project data loading."""

from pathlib import Path

import pytest

from vir.contracts.observation import HandleState
from vir.errors import ContractError
from vir.project.loader import load_cases, load_project

PROJECT = Path("projects/synthetic_wall")


def test_load_synthetic_project_valid() -> None:
    """The reference project loads and validates."""
    project = load_project(PROJECT)
    assert project.project_id == "synthetic_wall"
    assert len(project.handles) == 4
    assert all(handle.face_id == "wall_front" for handle in project.handles)


def test_bad_unit_rejected_message(tmp_path: Path) -> None:
    """A cm world file is rejected with the filename and field path."""
    project = tmp_path / "bad"
    project.mkdir()
    for name in ("world.json", "spec.json", "appearance.json"):
        (project / name).write_text((PROJECT / name).read_text(encoding="utf-8"), encoding="utf-8")
    payload = (project / "world.json").read_text(encoding="utf-8")
    payload = payload.replace('"unit": "m"', '"unit": "cm"')
    (project / "world.json").write_text(payload, encoding="utf-8")
    with pytest.raises(ContractError, match="world.json") as excinfo:
        load_project(project)
    assert "unit" in str(excinfo.value)


def test_cases_reference_existing_handles() -> None:
    """Every case references a handle declared by the project."""
    project = load_project(PROJECT)
    handle_ids = {handle.handle_id for handle in project.handles}
    cases = load_cases(PROJECT)
    assert cases
    assert all(case.handle_id in handle_ids for case in cases)


def test_appearance_covers_four_states() -> None:
    """Appearance data covers all four present states for a handle."""
    project = load_project(PROJECT)
    states = {
        item.state
        for item in project.appearance
        if item.handle_id == "h_world_left"
    }
    assert states == {
        HandleState.default,
        HandleState.hover,
        HandleState.active,
        HandleState.disabled,
    }
