"""Acceptance tests for failure artifacts."""

import csv
import json
from pathlib import Path

import numpy as np

from vir.contracts.results import CaseResult, CaseVerdict, PredicateResult, Status
from vir.report.artifacts import CURVE_COLUMNS, dump_failure_artifacts
from vir.testing.synthetic import make_calibration, make_drag_trace
from vir.trace.store import save_trace


def _case(predicate: str = "A3") -> CaseResult:
    return CaseResult(
        case_id="P0",
        verdict=CaseVerdict.FAIL,
        predicates=[
            PredicateResult(
                predicate=predicate,
                status=Status.FAIL,
                value=1.0,
                tau={"p50": 2.0, "p95": 4.0, "max": 8.0} if predicate == "A3" else 0.05,
                mdr=1.0,
                sigma=0.1,
                feasible=True,
            )
        ],
        degradations=[],
        delta_ms=33.0,
        artifacts_dir=None,
    )


def _saved(tmp_path: Path, count: int = 60):
    trace = make_drag_trace()
    rng = np.random.default_rng(0)
    frames = {
        ref.index: rng.integers(0, 256, size=(120, 160, 3), dtype=np.uint8)
        for ref in trace.frames[:count]
    }
    trace.frames = trace.frames[:count]
    trace.observations = trace.observations[:count]
    run_dir = save_trace(trace, frames, tmp_path)
    return trace, run_dir, frames


def test_csv_columns_and_rows(tmp_path: Path) -> None:
    """curves.csv has the frozen columns and one row per frame."""
    trace, run_dir, _ = _saved(tmp_path)
    out = run_dir / "artifacts"
    dump_failure_artifacts(trace, _case(), out)
    with (out / "curves.csv").open(encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == CURVE_COLUMNS
    assert len(rows) == len(trace.frames) + 1


def test_frames_annotated_saved(tmp_path: Path) -> None:
    """At most 11 annotated frames are saved around the failure."""
    trace, run_dir, _ = _saved(tmp_path)
    out = run_dir / "artifacts"
    dump_failure_artifacts(trace, _case(), out)
    images = list(out.glob("frame_*.png"))
    assert 1 <= len(images) <= 11


def test_lag_json_fields(tmp_path: Path) -> None:
    """lag.json contains delta, correlation and residual quantiles."""
    trace, run_dir, _ = _saved(tmp_path)
    out = run_dir / "artifacts"
    dump_failure_artifacts(trace, _case(), out)
    payload = json.loads((out / "lag.json").read_text(encoding="utf-8"))
    expected = {"delta_s", "delta_ms", "corr", "residual_p50", "residual_p95", "residual_max"}
    assert expected <= set(payload)


def test_world_csv_only_for_world_failure(tmp_path: Path) -> None:
    """world.csv is emitted only for world-domain failures with calibration."""
    trace, run_dir, _ = _saved(tmp_path)
    calib = make_calibration((1280, 720), 100.0, perspective=False).faces[0]
    world_out = run_dir / "world_artifacts"
    dump_failure_artifacts(trace, _case("A8"), world_out, calib=calib)
    assert (world_out / "world.csv").exists()
    pixel_out = run_dir / "pixel_artifacts"
    dump_failure_artifacts(trace, _case("A3"), pixel_out, calib=calib)
    assert not (pixel_out / "world.csv").exists()
