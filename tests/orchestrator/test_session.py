"""Acceptance tests for session orchestration and CLI plumbing."""

import time
from pathlib import Path

import numpy as np

from vir.assertions.engine import evaluate_trace
from vir.cli import exit_code_for
from vir.contracts.intent import Button, IntentEvent, IntentKind, Phase
from vir.contracts.observation import HandleClass, HandleState, Observation
from vir.contracts.results import CaseVerdict
from vir.contracts.trace import FrameObservations
from vir.orchestrator.session import run_case
from vir.project.loader import load_cases, load_project
from vir.testing.synthetic import make_calibration
from vir.tolerance.sigma import SigmaInputs
from vir.trace.store import load_trace

PROJECT = Path("projects/synthetic_wall")


class _Source:
    def __init__(self) -> None:
        self.started = False

    def start(self) -> None:
        self.started = True

    def grab(self):
        time.sleep(0.0002)
        return time.perf_counter(), np.zeros((20, 30, 3), dtype=np.uint8)

    def stop(self) -> None:
        self.started = False


class _Driver:
    clock_domain = "os_monotonic"

    def _event(self, x, y, kind, phase, button):
        return IntentEvent(
            t=time.perf_counter(), x=x, y=y, button=button, kind=kind, phase=phase
        )

    def move(self, x_uv: float, y_uv: float):
        return self._event(x_uv, y_uv, IntentKind.move, Phase.drag, Button.left)

    def press(self, button: str = "left"):
        return self._event(0.2, 0.5, IntentKind.down, Phase.drag, Button.left)

    def release(self, button: str = "left"):
        return self._event(0.5, 0.5, IntentKind.up, Phase.drag, Button.none)


class _Perception:
    viewport_size = (1280, 720)

    def process_frame(self, t: float, index: int, img: np.ndarray) -> FrameObservations:
        observation = Observation(
            id="h_world_left",
            uv=(0.3, 0.5),
            confidence=0.9,
            bbox=(0.29, 0.49, 0.31, 0.51),
            handle_class=HandleClass.world_space,
            state=HandleState.active,
            appearance="0123456789abcdef",
        )
        return FrameObservations(t=t, frame_index=index, observations=[observation])


def _run(tmp_path: Path):
    project = load_project(PROJECT)
    case = load_cases(PROJECT)[0]
    spec = next(handle for handle in project.handles if handle.handle_id == case.handle_id)
    calib = make_calibration((1280, 720), 100.0, perspective=False)
    return run_case(
        _Source(),
        _Driver(),
        _Perception(),
        spec,
        case,
        tmp_path,
        calib=calib,
        realtime=False,
    )


def test_run_case_with_mocks_produces_trace_and_result(tmp_path: Path) -> None:
    """A mocked run writes a trace directory and a report."""
    result = _run(tmp_path)
    run_dirs = [path for path in tmp_path.iterdir() if path.is_dir()]
    assert run_dirs
    run_dir = run_dirs[0]
    assert (run_dir / "trace.json").exists()
    assert (run_dir / "artifacts" / "report.md").exists()
    assert result.case_id == "P0_front_normal"


def test_evaluate_offline_equals_online(tmp_path: Path) -> None:
    """Offline replay of the stored trace equals the online result."""
    result = _run(tmp_path)
    run_dir = next(path for path in tmp_path.iterdir() if path.is_dir())
    trace = load_trace(run_dir)
    project = load_project(PROJECT)
    case = load_cases(PROJECT)[0]
    spec = next(handle for handle in project.handles if handle.handle_id == case.handle_id)
    calib = make_calibration((1280, 720), 100.0, perspective=False)
    offline = evaluate_trace(trace, spec, calib, SigmaInputs(), case.predicates)
    assert offline.model_dump_json() == result.model_dump_json()


def test_cli_exit_codes() -> None:
    """Verdicts map to the frozen process exit codes."""
    assert exit_code_for(CaseVerdict.PASS) == 0
    assert exit_code_for(CaseVerdict.FAIL) == 1
    assert exit_code_for(CaseVerdict.INFEASIBLE) == 2


def test_cli_evaluate_roundtrip(tmp_path: Path) -> None:
    """The evaluate subcommand reads a trace and writes a report."""
    _run(tmp_path)
    run_dir = next(path for path in tmp_path.iterdir() if path.is_dir())
    from vir.cli import main

    out = tmp_path / "cli_report"
    code = main(
        [
            "evaluate",
            "--trace",
            str(run_dir),
            "--project",
            str(PROJECT),
            "--case",
            "P0_front_normal",
            "--out",
            str(out),
        ]
    )
    assert code in (0, 1, 2)
    assert (out / "report.md").exists()
