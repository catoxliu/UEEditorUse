"""Unit tests for the SendInput driver and scheduler."""

import numpy as np

from vir.contracts.intent import IntentKind
from vir_platform_win.input import SendInputDriver, schedule_stream


class _Transport:
    def __init__(self) -> None:
        self.calls: list[tuple[str, object]] = []

    def move_abs(self, point) -> None:
        self.calls.append(("move", tuple(point)))

    def button(self, down: bool) -> None:
        self.calls.append(("down" if down else "up", None))


def _driver() -> tuple[SendInputDriver, _Transport]:
    transport = _Transport()
    driver = SendInputDriver(
        viewport_rect=(0, 0, 1280, 720),
        monitor_origin=(0, 0),
        transport=transport,
        virtual_desktop=(0, 0, 1920, 1080),
    )
    return driver, transport


def test_intent_events_recorded() -> None:
    """Events mirror the input sequence with increasing timestamps."""
    driver, transport = _driver()
    events = [
        driver.move(0.2, 0.5),
        driver.press("left"),
        driver.move(0.3, 0.5),
        driver.move(0.4, 0.5),
        driver.release("left"),
    ]
    assert [event.kind for event in events] == [
        IntentKind.move,
        IntentKind.down,
        IntentKind.move,
        IntentKind.move,
        IntentKind.up,
    ]
    assert all(right.t > left.t for left, right in zip(events, events[1:], strict=False))
    assert [call[0] for call in transport.calls] == ["move", "down", "move", "move", "up"]


def test_stream_rate_120hz_mock() -> None:
    """A 100-event stream is paced at about 120 Hz."""
    driver, _ = _driver()
    events = [("move", 0.2 + 0.001 * index, 0.5) for index in range(100)]
    recorded = schedule_stream(driver, events, rate_hz=120.0)
    intervals = np.diff([event.t for event in recorded])
    np.testing.assert_allclose(np.median(intervals), 1.0 / 120.0, atol=0.002)


def test_no_teleport_drag() -> None:
    """Adjacent moves never jump beyond v/rate * 1.5."""
    driver, _ = _driver()
    count = 60
    xs = np.linspace(0.2, 0.6, count)
    events = [("down", xs[0], 0.5)]
    events += [("move", float(x), 0.5) for x in xs]
    events.append(("up", xs[-1], 0.5))
    recorded = schedule_stream(driver, events, rate_hz=120.0)
    moves = [event for event in recorded if event.kind is IntentKind.move]
    steps = np.abs(np.diff([event.x for event in moves])) * 1280
    assert steps.max() <= (xs[-1] - xs[0]) * 1280 / (count - 1) * 1.5
