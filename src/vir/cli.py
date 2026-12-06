"""Command line entry point for the vir framework."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from vir.assertions.engine import evaluate_trace
from vir.contracts.calibration import CalibrationBundle, FaceCalibrationData
from vir.contracts.results import CaseResult, CaseVerdict, Status
from vir.errors import VirError
from vir.project.loader import load_cases, load_project
from vir.report.artifacts import dump_failure_artifacts
from vir.report.render import render_report
from vir.testing.selftest import run_selftest
from vir.tolerance.derive import ToleranceContext, derive_tolerances
from vir.tolerance.sigma import SigmaInputs
from vir.trace.store import load_trace


def exit_code_for(verdict: CaseVerdict) -> int:
    """Map a case verdict to the frozen CLI exit code."""
    if verdict is CaseVerdict.PASS:
        return 0
    if verdict is CaseVerdict.FAIL:
        return 1
    return 2


def exit_code_for_result(result: CaseResult) -> int:
    """Map a full case result to a CLI exit code."""
    if result.verdict is CaseVerdict.PASS and not result.degradations:
        return 0
    if result.verdict is CaseVerdict.FAIL:
        return 1
    if result.verdict is CaseVerdict.PASS and result.degradations:
        return 2
    return exit_code_for(result.verdict)


def _load_calibration(path: Path | None) -> CalibrationBundle | FaceCalibrationData | None:
    if path is None:
        return None
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if "faces" in payload:
        return CalibrationBundle.model_validate(payload)
    return FaceCalibrationData.model_validate(payload)


def _cmd_evaluate(args: argparse.Namespace) -> int:
    trace = load_trace(Path(args.trace))
    project = load_project(Path(args.project))
    cases = load_cases(Path(args.project))
    case = next((item for item in cases if item.case_id == args.case), None)
    if case is None:
        raise VirError(f"unknown case {args.case!r}")
    spec = next((item for item in project.handles if item.handle_id == case.handle_id), None)
    if spec is None:
        raise VirError(f"unknown handle {case.handle_id!r}")
    calib = _load_calibration(Path(args.calibration) if args.calibration else None)
    sigma = SigmaInputs()
    if args.sigma_json:
        sigma = SigmaInputs.from_dict(json.loads(Path(args.sigma_json).read_text(encoding="utf-8")))
    result = evaluate_trace(trace, spec, calib, sigma, case.predicates)
    out_dir = Path(args.out) if args.out else Path(args.trace) / "artifacts"
    render_report([result], out_dir, sigma_inputs=sigma.to_dict())
    if any(item.status is Status.FAIL for item in result.predicates):
        dump_failure_artifacts(trace, result, out_dir)
    print(f"{result.case_id}: {result.verdict.value}")
    return exit_code_for_result(result)


def _cmd_selftest(args: argparse.Namespace) -> int:
    report = run_selftest(seeds=args.seeds)
    output = Path(args.out)
    output.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    print(f"selftest ok={report.ok} rows={len(report.rows)}")
    return 0 if report.ok else 1


def _cmd_derive(args: argparse.Namespace) -> int:
    project = load_project(Path(args.project))
    calib = _load_calibration(Path(args.calibration) if args.calibration else None)
    sigma = SigmaInputs()
    if args.sigma_json:
        sigma = SigmaInputs.from_dict(json.loads(Path(args.sigma_json).read_text(encoding="utf-8")))
    rows = {}
    for spec in project.handles:
        context = ToleranceContext(
            handle_uv_px=(640.0, 360.0),
            viewport_size=(1280, 720),
            other_handle_count=max(0, len(project.handles) - 1),
            drag_frame_count=120,
            hover_baseline_p0=0.0,
            travel_px=400.0,
            mean_speed_px_s=200.0,
        )
        tolerance_rows = derive_tolerances(spec, calib, sigma, context)
        rows[spec.handle_id] = {
            key: value.model_dump() for key, value in tolerance_rows.items()
        }
    Path(args.out).write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(prog="vir")
    sub = parser.add_subparsers(dest="command", required=True)

    evaluate = sub.add_parser("evaluate", help="offline trace evaluation")
    evaluate.add_argument("--trace", required=True)
    evaluate.add_argument("--project", required=True)
    evaluate.add_argument("--case", required=True)
    evaluate.add_argument("--calibration")
    evaluate.add_argument("--sigma-json")
    evaluate.add_argument("--out")
    evaluate.set_defaults(func=_cmd_evaluate)

    selftest = sub.add_parser("selftest", help="fault-injection self-test")
    selftest.add_argument("--seeds", type=int, default=30)
    selftest.add_argument("--out", default="selftest_report.json")
    selftest.set_defaults(func=_cmd_selftest)

    derive = sub.add_parser("derive", help="derive tolerance rows")
    derive.add_argument("--project", required=True)
    derive.add_argument("--calibration")
    derive.add_argument("--sigma-json")
    derive.add_argument("--out", default="tolerances.json")
    derive.set_defaults(func=_cmd_derive)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return its process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except VirError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3
