"""Acceptance tests for trace persistence."""

import json
from pathlib import Path

import numpy as np
import pytest

from vir.contracts.intent import PhaseWindows
from vir.contracts.observation import HandleClass, HandleState, Observation
from vir.contracts.trace import FrameObservations, FrameRef, Trace, TraceMeta
from vir.errors import ContractError
from vir.trace.store import load_frame, load_trace, save_trace


def _trace() -> Trace:
    observation = Observation(
        id="h1",
        uv=(0.5, 0.5),
        confidence=0.9,
        bbox=(0.45, 0.45, 0.55, 0.55),
        handle_class=HandleClass.screen_space,
        state=HandleState.hover,
        appearance="0123456789abcdef",
    )
    return Trace(
        meta=TraceMeta(
            schema_version="1.0",
            run_id="0123456789abcdef0123456789abcdef",
            case_id="P0",
            created_at="2026-12-07T10:00:00",
            viewport_rect=(0, 0, 1280, 720),
            dpi_scale=1.0,
            monitor_origin=(0, 0),
            color_space="srgb",
            render_profile_id="synthetic-default",
            intent_clock_domain="os_monotonic",
            camera_fingerprint="0123456789abcdef",
            platform="synthetic",
            sigma_inputs={},
        ),
        frames=[
            FrameRef(t=0.0, index=0, full_path="frames/000000.png"),
            FrameRef(t=0.1, index=1, full_path="frames/000001.png"),
        ],
        intent=[],
        observations=[
            FrameObservations(t=0.0, frame_index=0, observations=[observation]),
            FrameObservations(t=0.1, frame_index=1, observations=[]),
        ],
        phases=PhaseWindows(
            hover=(0.0, 0.5),
            drag=(0.5, 1.0),
            settle=(1.0, 1.5),
            press_t=0.5,
            release_t=1.0,
        ),
        calibration_id=None,
    )


def _frames() -> dict[int, np.ndarray]:
    rng = np.random.default_rng(0)
    return {
        0: rng.integers(0, 256, size=(12, 16, 3), dtype=np.uint8),
        1: rng.integers(0, 256, size=(12, 16, 3), dtype=np.uint8),
    }


def test_save_load_roundtrip_equal_model(tmp_path: Path) -> None:
    """A saved trace loads back equal to the original model."""
    trace = _trace()
    trace_dir = save_trace(trace, _frames(), tmp_path)
    assert trace_dir.name == trace.meta.run_id
    assert load_trace(trace_dir) == trace


def test_frame_pixels_lossless(tmp_path: Path) -> None:
    """PNG roundtrip is pixel-exact and preserves RGB channel order."""
    trace = _trace()
    frames = _frames()
    trace_dir = save_trace(trace, frames, tmp_path)
    for ref in trace.frames:
        loaded = load_frame(trace_dir, ref)
        np.testing.assert_array_equal(loaded, frames[ref.index])


def test_version_mismatch_raises(tmp_path: Path) -> None:
    """A schema version mismatch raises ContractError."""
    trace = _trace()
    trace_dir = save_trace(trace, _frames(), tmp_path)
    payload = json.loads((trace_dir / "trace.json").read_text(encoding="utf-8"))
    payload["meta"]["schema_version"] = "9.9"
    (trace_dir / "trace.json").write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ContractError, match="schema_version mismatch"):
        load_trace(trace_dir)


def test_layout_paths(tmp_path: Path) -> None:
    """Frames live under frames/000000.png and artifacts/ is created."""
    trace = _trace()
    trace_dir = save_trace(trace, _frames(), tmp_path)
    assert (trace_dir / "trace.json").exists()
    assert (trace_dir / "frames" / "000000.png").exists()
    assert (trace_dir / "artifacts").is_dir()


def test_missing_frame_pixels_raises(tmp_path: Path) -> None:
    """Every referenced frame must be supplied."""
    trace = _trace()
    frames = _frames()
    del frames[1]
    with pytest.raises(ContractError, match="missing pixel data"):
        save_trace(trace, frames, tmp_path)
