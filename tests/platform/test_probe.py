"""Acceptance tests for the pure probe evaluation."""

from vir_platform_win.probe import evaluate_probe


def _steps(d1: float = 10.0, d2: float = 10.5) -> list[dict]:
    return [
        {"step": 1, "name": "cursor_visible", "displacement_px": 0.0},
        {"step": 2, "name": "hover", "displacement_px": 1.0},
        {"step": 3, "name": "single_move", "displacement_px": d1, "repeat_displacement_px": d2},
        {"step": 4, "name": "click", "displacement_px": 0.0},
        {"step": 5, "name": "drag", "displacement_px": d1, "repeat_displacement_px": d2},
    ]


def test_probe_pass_criteria() -> None:
    """Steps 3 and 5 pass when movement exceeds 3 sigma and repeats within 20%."""
    report = evaluate_probe(_steps(), sigma_px=1.0)
    assert report.passed
    assert all(step.status == "pass" for step in report.steps if step.step in (3, 5))


def test_probe_fail_no_displacement() -> None:
    """Zero displacement on a required step fails the probe."""
    report = evaluate_probe(_steps(d1=0.0, d2=0.0), sigma_px=1.0)
    assert not report.passed
    assert report.steps[2].detail == "no_displacement"


def test_probe_irreproducible_fails() -> None:
    """A 50% run-to-run difference fails the probe."""
    report = evaluate_probe(_steps(d1=10.0, d2=15.0), sigma_px=1.0)
    assert not report.passed
    assert report.steps[2].detail == "irreproducible"
