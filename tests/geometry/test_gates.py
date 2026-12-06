"""Acceptance tests for calibration gates."""

import numpy as np
import pytest

from vir.geometry.gates import derive_validity, run_gates, sigma_h_rel
from vir.geometry.homography import HomographySolution

GOOD_H = np.array([[100.0, 0.0, 20.0], [0.0, 100.0, 30.0], [0.0, 0.0, 1.0]])
GOOD = HomographySolution(H=GOOD_H, condition_number=10.0)


def test_holdout_px_gate_boundary() -> None:
    """holdout_px fails at >= 1.0 px and passes just below."""
    assert run_gates(GOOD, [0.999, 0.2], [0.001, 0.002], [0.001]) == []
    assert "holdout_px" in run_gates(GOOD, [1.0, 0.2], [0.001, 0.002], [0.001])


def test_holdout_world_gate_boundary() -> None:
    """holdout_world fails at >= 0.005 m."""
    assert run_gates(GOOD, [0.2, 0.3], [0.004999, 0.001], [0.001]) == []
    assert "holdout_world" in run_gates(GOOD, [0.2, 0.3], [0.005, 0.001], [0.001])


def test_condition_gate_boundary() -> None:
    """condition fails at >= 100."""
    assert run_gates(HomographySolution(GOOD_H, 99.999), [0.2, 0.2], [0.001, 0.001], [0.001]) == []
    failures = run_gates(HomographySolution(GOOD_H, 100.0), [0.2, 0.2], [0.001, 0.001], [0.001])
    assert "condition" in failures
    assert derive_validity(failures) == "invalid"


def test_length_consistency_gate_boundary() -> None:
    """length_consistency fails when any relative error reaches 1%."""
    assert run_gates(GOOD, [0.2, 0.2], [0.001, 0.001], [0.0099]) == []
    assert "length_consistency" in run_gates(GOOD, [0.2, 0.2], [0.001, 0.001], [0.01])


def test_degenerate_gate() -> None:
    """A singular H is flagged degenerate."""
    singular = HomographySolution(H=np.zeros((3, 3)), condition_number=1.0)
    assert "degenerate" in run_gates(singular, [0.2, 0.2], [0.001, 0.001], [0.001])


def test_no_holdout_gate() -> None:
    """Fewer than two holdout points is a gate failure."""
    failures = run_gates(GOOD, [0.2], [0.001], [0.001])
    assert "no_holdout" in failures
    assert derive_validity(failures) == "pixel_only"


def test_validity_mapping() -> None:
    """Validity has exactly three branches."""
    assert derive_validity([]) == "full"
    assert derive_validity(["holdout_px", "no_holdout"]) == "pixel_only"
    assert derive_validity(["degenerate"]) == "invalid"
    assert derive_validity(["condition", "holdout_px"]) == "invalid"


def test_sigma_h_rel_formula() -> None:
    """sigma_H_rel is RMS holdout world residual over mean known length."""
    value = sigma_h_rel([0.001, 0.002], [4.0, 3.0])
    assert value == pytest.approx(np.sqrt(2.5e-6) / 3.5, rel=1e-12)
    assert sigma_h_rel([0.002, 0.001], [{"length_m": 4.0}, {"length_m": 3.0}]) == pytest.approx(
        value
    )


def test_sigma_h_rel_no_holdout_is_inf() -> None:
    """No holdout points yields inf and cannot be full validity."""
    assert sigma_h_rel([], [4.0]) == float("inf")
    assert sigma_h_rel(None, [4.0]) == float("inf")
    assert derive_validity(run_gates(GOOD, [], [], [])) == "pixel_only"
