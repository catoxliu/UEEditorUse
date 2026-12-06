"""SendInput mouse driver and 120 Hz stream scheduler."""

from __future__ import annotations

import ctypes
import sys
import time
from collections.abc import Sequence
from typing import Any

from vir.contracts.intent import Button, IntentEvent, IntentKind, Phase
from vir.geometry.coords import client_to_screen, uv_to_px
from vir_platform_win.dpi import get_virtual_desktop_rect, screen_to_absolute

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004

ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong


class MOUSEINPUT(ctypes.Structure):
    """Win32 MOUSEINPUT structure."""

    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    """Win32 INPUT structure."""

    _anonymous_ = ("union",)
    _fields_ = [("type", ctypes.c_ulong), ("union", _INPUTUNION)]


def _send_input(move_abs: tuple[int, int] | None = None, button_down: bool | None = None) -> None:
    if sys.platform != "win32":
        raise OSError("SendInput is only available on Windows")
    inputs: list[INPUT] = []
    if move_abs is not None:
        entry = INPUT()
        entry.type = 0
        entry.mi = MOUSEINPUT(
            move_abs[0],
            move_abs[1],
            0,
            MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK,
            0,
            0,
        )
        inputs.append(entry)
    if button_down is not None:
        entry = INPUT()
        entry.type = 0
        entry.mi = MOUSEINPUT(
            0,
            0,
            0,
            MOUSEEVENTF_LEFTDOWN if button_down else MOUSEEVENTF_LEFTUP,
            0,
            0,
        )
        inputs.append(entry)
    if not inputs:
        return
    array = (INPUT * len(inputs))(*inputs)
    ctypes.windll.user32.SendInput(len(inputs), array, ctypes.sizeof(INPUT))


class SendInputDriver:
    """InputDriver implementation using absolute virtual-desktop coordinates."""

    clock_domain = "os_monotonic"

    def __init__(
        self,
        viewport_rect: tuple[int, int, int, int],
        monitor_origin: tuple[int, int],
        transport: Any = None,
        virtual_desktop: tuple[int, int, int, int] | None = None,
    ) -> None:
        self.viewport_rect = viewport_rect
        self.monitor_origin = monitor_origin
        self.transport = transport
        self.virtual_desktop = virtual_desktop or get_virtual_desktop_rect()
        self.pressed = False
        self.phase = Phase.hover

    def _send_move(self, absolute: tuple[int, int]) -> None:
        if self.transport is None:
            _send_input(move_abs=absolute)
        elif hasattr(self.transport, "move_abs"):
            self.transport.move_abs(absolute)
        elif callable(self.transport):
            self.transport("move", absolute)
        else:
            self.transport.move(absolute)

    def _send_button(self, down: bool) -> None:
        if self.transport is None:
            _send_input(button_down=down)
        elif hasattr(self.transport, "button"):
            self.transport.button(down)
        elif callable(self.transport):
            self.transport("down" if down else "up", None)
        else:
            self.transport.press() if down else self.transport.release()

    def _absolute(self, x_uv: float, y_uv: float) -> tuple[int, int]:
        px = uv_to_px((x_uv, y_uv), (self.viewport_rect[2], self.viewport_rect[3]))
        screen = client_to_screen(px, self.viewport_rect)
        return screen_to_absolute(float(screen[0]), float(screen[1]), self.virtual_desktop)

    def move(self, x_uv: float, y_uv: float) -> IntentEvent:
        """Move the pointer and return the recorded intent event."""
        self._send_move(self._absolute(x_uv, y_uv))
        button = Button.left if self.pressed else Button.none
        return IntentEvent(
            t=time.perf_counter(),
            x=float(x_uv),
            y=float(y_uv),
            button=button,
            kind=IntentKind.move,
            phase=self.phase,
        )

    def press(self, button: str = "left") -> IntentEvent:
        """Press a mouse button."""
        del button
        self._send_button(True)
        self.pressed = True
        event = IntentEvent(
            t=time.perf_counter(),
            x=0.0,
            y=0.0,
            button=Button.left,
            kind=IntentKind.down,
            phase=Phase.drag,
        )
        self.phase = Phase.drag
        return event

    def release(self, button: str = "left") -> IntentEvent:
        """Release a mouse button."""
        del button
        self._send_button(False)
        self.pressed = False
        event = IntentEvent(
            t=time.perf_counter(),
            x=0.0,
            y=0.0,
            button=Button.none,
            kind=IntentKind.up,
            phase=Phase.drag,
        )
        self.phase = Phase.settle
        return event

    def schedule_stream(
        self, events: Sequence[tuple[str, float, float]], rate_hz: float = 120.0
    ) -> list[IntentEvent]:
        """Schedule a stream of move/down/up events at a fixed rate."""
        return schedule_stream(self, events, rate_hz)


def schedule_stream(
    driver: SendInputDriver,
    events: Sequence[tuple[str, float, float]],
    rate_hz: float = 120.0,
) -> list[IntentEvent]:
    """Send events on a perf_counter-paced schedule without teleporting the cursor."""
    if rate_hz <= 0.0:
        raise ValueError("rate_hz must be positive")
    interval = 1.0 / rate_hz
    start = time.perf_counter()
    recorded: list[IntentEvent] = []
    for index, (kind, x_uv, y_uv) in enumerate(events):
        target = start + index * interval
        while time.perf_counter() < target:
            pass
        if kind == "move":
            recorded.append(driver.move(x_uv, y_uv))
        elif kind == "down":
            recorded.append(driver.press("left"))
        elif kind == "up":
            recorded.append(driver.release("left"))
        else:
            raise ValueError(f"unknown event kind {kind!r}")
    return recorded
