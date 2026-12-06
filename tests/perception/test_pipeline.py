"""Acceptance tests for the perception pipeline."""

import numpy as np
import pytest

from vir.contracts.observation import HandleState
from vir.contracts.project import AppearanceKey
from vir.contracts.trace import FrameObservations
from vir.errors import DegradedCapability
from vir.perception.pipeline import PerceptionPipeline


def _keys() -> list[AppearanceKey]:
    return [
        AppearanceKey(
            handle_id="h1",
            state=HandleState.hover,
            key_type="color",
            color_hsv_min=(20, 150, 150),
            color_hsv_max=(40, 255, 255),
        ),
        AppearanceKey(
            handle_id="h1",
            state=HandleState.active,
            key_type="color",
            color_hsv_min=(0, 150, 150),
            color_hsv_max=(10, 255, 255),
        ),
    ]


def _frame(color: tuple[int, int, int], center: tuple[int, int] = (60, 60)) -> np.ndarray:
    image = np.zeros((120, 160, 3), dtype=np.uint8)
    ys, xs = np.mgrid[0:120, 0:160]
    mask = (xs - center[0]) ** 2 + (ys - center[1]) ** 2 <= 8**2
    image[mask] = color
    return image


def test_pipeline_output_contract_valid() -> None:
    """Pipeline output passes the FrameObservations contract."""
    pipeline = PerceptionPipeline.init_from_keys(_keys())
    frame = pipeline.process_frame(0.0, 0, _frame((255, 255, 0)))
    assert isinstance(frame, FrameObservations)
    assert FrameObservations.model_validate(frame.model_dump()) == frame
    assert len(frame.observations) == 1


def test_state_transition_detected() -> None:
    """A color change from hover-yellow to active-red is classified."""
    pipeline = PerceptionPipeline.init_from_keys(_keys())
    pipeline.process_frame(0.0, 0, _frame((255, 255, 0)))
    transition = pipeline.process_frame(0.1, 1, _frame((255, 0, 0)))
    assert transition.observations[0].state is HandleState.active


def test_drag_no_id_switch_120_frames() -> None:
    """A moving handle keeps its id for 120 frames."""
    pipeline = PerceptionPipeline.init_from_keys(_keys())
    ids = set()
    for index in range(120):
        center = (40 + (index if index < 60 else 119 - index), 60)
        frame = pipeline.process_frame(index / 60.0, index, _frame((255, 255, 0), center))
        ids.update(observation.id for observation in frame.observations if observation.uv)
    assert len(ids) == 1


def test_missing_explicit_when_occluded() -> None:
    """A black frame produces an explicit missing placeholder with the same id."""
    pipeline = PerceptionPipeline.init_from_keys(_keys())
    first = pipeline.process_frame(0.0, 0, _frame((255, 255, 0)))
    handle_id = first.observations[0].id
    occluded = pipeline.process_frame(0.1, 1, np.zeros((120, 160, 3), dtype=np.uint8))
    missing = next(
        observation for observation in occluded.observations if observation.id == handle_id
    )
    assert missing.state is HandleState.missing
    assert missing.uv is None


def test_level_c_degradation_registered() -> None:
    """Level C is a registration point that degrades explicitly by default."""
    pipeline = PerceptionPipeline.init_from_keys(_keys())
    with pytest.raises(DegradedCapability) as excinfo:
        pipeline.run_level_c(np.zeros((10, 10, 3), dtype=np.uint8))
    assert excinfo.value.code == "level_c_not_installed"
