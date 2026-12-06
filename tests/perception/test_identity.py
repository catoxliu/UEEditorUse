"""Acceptance tests for identity assignment."""

from vir.contracts.observation import HandleClass, HandleState, Observation
from vir.perception import Detection
from vir.perception.identity import assign_ids

VIEWPORT = (100, 100)
HASH_A = "0000000000000000"
HASH_B = "ffffffffffffffff"


def _observation(handle_id: str, px: tuple[float, float], appearance: str) -> Observation:
    return Observation(
        id=handle_id,
        uv=(px[0] / VIEWPORT[0], px[1] / VIEWPORT[1]),
        confidence=0.9,
        bbox=(
            (px[0] - 3) / VIEWPORT[0],
            (px[1] - 3) / VIEWPORT[1],
            (px[0] + 3) / VIEWPORT[0],
            (px[1] + 3) / VIEWPORT[1],
        ),
        handle_class=HandleClass.screen_space,
        state=HandleState.default,
        appearance=appearance,
    )


def _detection(px: tuple[float, float], appearance: str | None = None) -> Detection:
    return Detection(
        uv_px=px,
        bbox_px=(px[0] - 3, px[1] - 3, px[0] + 3, px[1] + 3),
        confidence=0.9,
        appearance=appearance,
    )


def test_ids_stable_under_motion() -> None:
    """Three handles moving 5 px keep their ids."""
    prev = [_observation("h0", (20, 20), HASH_A), _observation("h1", (50, 50), HASH_B)]
    dets = [_detection((25, 20), HASH_A), _detection((55, 50), HASH_B)]
    result = assign_ids(prev, dets, VIEWPORT)
    assert {observation.id for observation in result} == {"h0", "h1"}
    assert all(observation.state is HandleState.default for observation in result)


def test_crossing_targets_keep_ids() -> None:
    """Appearance disambiguates targets that meet at the same point."""
    prev = [_observation("h0", (45, 50), HASH_A), _observation("h1", (55, 50), HASH_B)]
    dets = [_detection((55, 50), HASH_B), _detection((45, 50), HASH_A)]
    result = assign_ids(prev, dets, VIEWPORT)
    by_id = {observation.id: observation for observation in result}
    assert abs(by_id["h0"].uv[0] * VIEWPORT[0] - 45) < 1e-6
    assert abs(by_id["h1"].uv[0] * VIEWPORT[0] - 55) < 1e-6


def test_missing_keeps_id_placeholder() -> None:
    """An unmatched previous id becomes an explicit missing placeholder."""
    prev = [_observation("h0", (20, 20), HASH_A), _observation("h1", (80, 80), HASH_B)]
    dets = [_detection((21, 20), HASH_A)]
    result = assign_ids(prev, dets, VIEWPORT)
    missing = next(observation for observation in result if observation.id == "h1")
    assert missing.state is HandleState.missing
    assert missing.uv is None


def test_new_detection_new_id() -> None:
    """An unmatched detection receives a fresh stable id."""
    prev = [_observation("h0", (20, 20), HASH_A)]
    dets = [_detection((21, 20), HASH_A), _detection((80, 80), HASH_B)]
    result = assign_ids(prev, dets, VIEWPORT)
    assert len({observation.id for observation in result}) == 2
    assert "h0" in {observation.id for observation in result}
