"""Acceptance tests for Windows DPI/coordinate helpers."""

import numpy as np

from vir.geometry.coords import client_to_screen, px_to_uv, screen_to_client, uv_to_px
from vir_platform_win.dpi import screen_to_absolute


def test_absolute_normalization_corners() -> None:
    """Virtual desktop corners map to 0 and 65535."""
    rect = (-1920, 0, 3840, 1080)
    assert screen_to_absolute(-1920, 0, rect) == (0, 0)
    assert screen_to_absolute(1919, 1079, rect) == (65535, 65535)


def test_negative_origin_monitor() -> None:
    """Negative monitor origins are handled by the normalization."""
    rect = (-1920, -120, 1920, 1080)
    assert screen_to_absolute(-1920, -120, rect) == (0, 0)
    assert screen_to_absolute(-1, 959, rect) == (65535, 65535)


def test_uv_to_screen_chain_zero_error() -> None:
    """uv -> px -> screen -> back roundtrips exactly."""
    viewport = (1280, 720)
    rect = (-1920, -120, 1920, 1080)
    uv = np.random.default_rng(0).random((100, 2))
    px = uv_to_px(uv, viewport)
    screen = client_to_screen(px, rect)
    back = px_to_uv(screen_to_client(screen, rect), viewport)
    np.testing.assert_allclose(back, uv, atol=1e-12, rtol=0)
