"""Windows DPI awareness and virtual-desktop coordinate helpers."""

from __future__ import annotations

import ctypes
import sys


def enable_dpi_awareness() -> None:
    """Enable per-monitor DPI awareness v2 as early as possible."""
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except (AttributeError, OSError):
        pass
    try:
        shcore = ctypes.windll.shcore
        shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        ctypes.windll.user32.SetProcessDPIAware()


def get_virtual_desktop_rect() -> tuple[int, int, int, int]:
    """Return the virtual desktop rect (x, y, width, height)."""
    if sys.platform != "win32":
        return (0, 0, 1920, 1080)
    user32 = ctypes.windll.user32
    x = int(user32.GetSystemMetrics(76))
    y = int(user32.GetSystemMetrics(77))
    width = int(user32.GetSystemMetrics(78))
    height = int(user32.GetSystemMetrics(79))
    return (x, y, width, height)


def get_client_rect(hwnd: int) -> tuple[int, int, int, int]:
    """Return the client area rect (x, y, width, height) in screen pixels."""
    if sys.platform != "win32":
        raise OSError("client rect is only available on Windows")

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", ctypes.c_long),
            ("top", ctypes.c_long),
            ("right", ctypes.c_long),
            ("bottom", ctypes.c_long),
        ]

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    rect = RECT()
    user32 = ctypes.windll.user32
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        raise OSError("GetClientRect failed")
    point = POINT(rect.left, rect.top)
    user32.ClientToScreen(hwnd, ctypes.byref(point))
    return (
        int(point.x),
        int(point.y),
        int(rect.right - rect.left),
        int(rect.bottom - rect.top),
    )


def get_monitor_info() -> dict[str, object]:
    """Return virtual desktop origin/size and DPI scale."""
    x, y, width, height = get_virtual_desktop_rect()
    scale = 1.0
    if sys.platform == "win32":
        try:
            scale = float(ctypes.windll.shcore.GetScaleFactorForDevice(0)) / 100.0
        except (AttributeError, OSError):
            scale = 1.0
    return {"origin": (x, y), "size": (width, height), "dpi_scale": scale}


def screen_to_absolute(
    x: float,
    y: float,
    virtual_desktop: tuple[int, int, int, int] | None = None,
) -> tuple[int, int]:
    """Normalize virtual-desktop screen pixels to SendInput's [0, 65535] range."""
    left, top, width, height = virtual_desktop or get_virtual_desktop_rect()
    if width <= 1 or height <= 1:
        raise ValueError(f"invalid virtual desktop size {width}x{height}")
    absolute_x = round((x - left) * 65535.0 / (width - 1))
    absolute_y = round((y - top) * 65535.0 / (height - 1))
    return (
        min(max(int(absolute_x), 0), 65535),
        min(max(int(absolute_y), 0), 65535),
    )
