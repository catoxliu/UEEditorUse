"""Acceptance tests for the coordinate conversion chain."""

import numpy as np

from vir.geometry.coords import (
    client_to_screen,
    px_to_uv,
    screen_to_client,
    uv_to_px,
)


def test_uv_px_roundtrip_zero_error() -> None:
    """Random uv points roundtrip through px within 1e-12."""
    rng = np.random.default_rng(0)
    uv = rng.random((1000, 2))
    viewport = (1280, 720)
    px = uv_to_px(uv, viewport)
    np.testing.assert_allclose(px_to_uv(px, viewport), uv, atol=1e-12, rtol=0)


def test_client_screen_negative_origin() -> None:
    """Negative monitor origins are translated correctly."""
    rect = (-1920, -120, 1920, 1080)
    client = np.array([[0.0, 0.0], [100.0, 50.0]])
    screen = client_to_screen(client, rect)
    np.testing.assert_allclose(screen, [[-1920.0, -120.0], [-1820.0, -70.0]])
    np.testing.assert_allclose(screen_to_client(screen, rect), client, atol=0)


def test_batch_shape() -> None:
    """Leading batch dimensions are preserved."""
    uv = np.zeros((3, 4, 2))
    uv[..., 0] = 0.5
    px = uv_to_px(uv, (200, 100))
    assert px.shape == (3, 4, 2)
    np.testing.assert_allclose(px[..., 0], 100.0)
    np.testing.assert_allclose(px[..., 1], 0.0)
