"""Acceptance tests for the evaluation engine."""

from vir.assertions import engine
from vir.assertions.engine import evaluate_trace
from vir.contracts.results import CaseVerdict, Status
from vir.errors import DegradedCapability
from vir.testing.synthetic import make_calibration, make_drag_trace
from vir.tolerance.sigma import SigmaInputs


def _spec(spec, delta_spec_px: float | None = None):
    if delta_spec_px is None:
        return spec.model_copy(update={"delta_spec_px": 10.0})
    return spec.model_copy(update={"delta_spec_px": delta_spec_px})


def test_perfect_trace_all_pass(spec) -> None:
    """A perfect trace passes A1 and A3-A7 and A13."""
    calib = make_calibration((1280, 720), 100.0, perspective=False)
    predicates = ["A1", "A3", "A4", "A5", "A6", "A7", "A13"]
    result = evaluate_trace(
        make_drag_trace(), _spec(spec), calib, SigmaInputs(), predicates
    )
    assert [item.status for item in result.predicates] == [Status.PASS] * len(predicates)
    assert result.verdict is CaseVerdict.PASS
    assert result.delta_ms is not None and abs(result.delta_ms - 33.0) < 5.0


def test_degradation_recorded_not_raised(spec, monkeypatch) -> None:
    """DegradedCapability becomes an explicit SKIPPED result plus a record."""
    def broken(*args, **kwargs):
        raise DegradedCapability("level_c_not_installed", "tracker unavailable")

    monkeypatch.setitem(engine._EVALUATORS, "A3", broken)
    calib = make_calibration((1280, 720), 100.0, perspective=False)
    result = evaluate_trace(
        make_drag_trace(), _spec(spec), calib, SigmaInputs(), ["A3"]
    )
    assert result.predicates[0].status is Status.SKIPPED
    assert result.predicates[0].reason == "level_c_not_installed"
    assert any(record.code == "level_c_not_installed" for record in result.degradations)


def test_deterministic(spec) -> None:
    """The same inputs produce byte-identical results."""
    calib = make_calibration((1280, 720), 100.0, perspective=False)
    trace = make_drag_trace()
    first = evaluate_trace(trace, _spec(spec), calib, SigmaInputs(), ["A1", "A3", "A13"])
    second = evaluate_trace(trace, _spec(spec), calib, SigmaInputs(), ["A1", "A3", "A13"])
    assert first.model_dump_json() == second.model_dump_json()


def test_infeasible_case_verdict(spec) -> None:
    """A passing but infeasible predicate yields INFEASIBLE, not PASS."""
    calib = make_calibration((1280, 720), 100.0, perspective=False)
    result = evaluate_trace(
        make_drag_trace(), _spec(spec, delta_spec_px=1.0), calib, SigmaInputs(), ["A1"]
    )
    assert result.predicates[0].status is Status.PASS
    assert not result.predicates[0].feasible
    assert result.verdict is CaseVerdict.INFEASIBLE


def test_unknown_predicate_rejected(spec) -> None:
    """Unknown predicate names are programmer errors, not silent skips."""
    calib = make_calibration((1280, 720), 100.0, perspective=False)
    try:
        evaluate_trace(make_drag_trace(), _spec(spec), calib, SigmaInputs(), ["A99"])
    except ValueError as exc:
        assert "A99" in str(exc)
    else:
        raise AssertionError("expected ValueError")
