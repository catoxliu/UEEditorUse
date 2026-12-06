"""Trace persistence: trace.json plus lossless frame PNGs (SPEC §5.8)."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from pydantic import ValidationError

from vir.contracts import SCHEMA_VERSION
from vir.contracts.trace import FrameRef, Trace
from vir.errors import ContractError


def _frame_relative_path(index: int) -> str:
    return f"frames/{index:06d}.png"


def _check_frame(image: np.ndarray) -> None:
    if image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] != 3:
        raise ContractError(
            f"frames must be HxWx3 uint8 RGB, got {image.dtype} {image.shape}"
        )


def save_trace(trace: Trace, frames: dict[int, np.ndarray], root: Path) -> Path:
    """Write a trace directory and return its path."""
    trace_dir = Path(root) / trace.meta.run_id
    frames_dir = trace_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    (trace_dir / "artifacts").mkdir(exist_ok=True)

    frame_indices = {frame.index for frame in trace.frames}
    extra = set(frames) - frame_indices
    if extra:
        raise ContractError(f"frames dict has indices absent from trace.frames: {sorted(extra)}")

    for frame in trace.frames:
        if frame.index not in frames:
            raise ContractError(f"missing pixel data for frame index {frame.index}")
        image = np.asarray(frames[frame.index])
        _check_frame(image)
        frame.full_path = _frame_relative_path(frame.index)
        path = trace_dir / frame.full_path
        path.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(path), cv2.cvtColor(image, cv2.COLOR_RGB2BGR)):
            raise ContractError(f"failed to write frame {path}")

    trace_json = trace_dir / "trace.json"
    trace_json.write_text(trace.model_dump_json(by_alias=True), encoding="utf-8")
    return trace_dir


def load_trace(trace_dir: Path) -> Trace:
    """Load and validate a trace directory."""
    trace_json = Path(trace_dir) / "trace.json"
    if not trace_json.exists():
        raise ContractError(f"trace.json not found in {trace_dir}")
    try:
        trace = Trace.model_validate_json(trace_json.read_text(encoding="utf-8"))
    except ValidationError as exc:
        raise ContractError(f"invalid trace.json in {trace_dir}: {exc}") from exc
    if trace.meta.schema_version != SCHEMA_VERSION:
        raise ContractError(
            "schema_version mismatch: "
            f"file has {trace.meta.schema_version!r}, expected {SCHEMA_VERSION!r}"
        )
    return trace


def load_frame(trace_dir: Path, ref: FrameRef) -> np.ndarray:
    """Load one stored frame as RGB uint8."""
    path = Path(trace_dir) / ref.full_path
    if not path.exists():
        raise ContractError(f"frame file not found: {path}")
    bgr = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if bgr is None:
        raise ContractError(f"failed to decode frame {path}")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
