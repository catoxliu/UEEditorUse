"""Acceptance tests for the sigma model."""

import pytest

from vir.tolerance.sigma import SigmaInputs, sigma_px


def test_default_sigma_px_with_quant() -> None:
    """Default sigma_px including quantization is about 1.2610 px."""
    assert sigma_px(SigmaInputs(), include_quant=True) == pytest.approx(1.2610, abs=1e-3)


def test_default_sigma_static() -> None:
    """Default static sigma without quantization is about 0.7681 px."""
    assert sigma_px(SigmaInputs(), include_quant=False) == pytest.approx(0.7681, abs=1e-3)


def test_snapshot_roundtrip() -> None:
    """to_dict/from_dict roundtrips exactly."""
    inputs = SigmaInputs(sigma_det=0.4, sigma_trk=0.6, sigma_rnd=0.2, sigma_q=0.9)
    assert SigmaInputs.from_dict(inputs.to_dict()) == inputs


def test_quantization_adds_in_quadrature() -> None:
    """Including quantization increases sigma by the quadrature term."""
    inputs = SigmaInputs()
    with_quant = sigma_px(inputs, True)
    without_quant = sigma_px(inputs, False)
    assert with_quant**2 == pytest.approx(without_quant**2 + inputs.sigma_q**2)
