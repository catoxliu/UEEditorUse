# UEEditorUse — Visual Interaction Regression Framework (vir)

> Engine-agnostic visual interaction regression. The `vir` kernel consumes only
> contracts and data; Windows and UE are adapters attached at five seams.
> Reference project: `synthetic_wall`, a synthetic wall with injectable defects.

## Status

T001–T059 are implemented. The kernel runs its full unit suite without Windows,
a display, or UE. Real-machine checks (`tests/e2e`, the UE 16-item M0, and UE
template data) remain manual or integration-only.

| Milestone | Command | Status |
|---|---|---|
| Frozen contracts (T001–T007) | `pytest tests/contracts tests/test_boundary.py` | Pass |
| M2 geometry (T008–T014) | `pytest tests/geometry` | Pass |
| M4/M5 assertions and replay (T015–T035) | `pytest tests/assertions tests/trace tests/stats tests/tolerance` + `vir selftest` | Pass |
| M3 perception (T036–T040) | `pytest tests/perception` | Pass |
| M1 L0 (T041–T043) | `pytest tests/l0` | Pass |
| Reporting (T044–T045) | `pytest tests/report` | Pass |
| Windows and probe (T046–T049) | `pytest tests/platform` | Pass; real-machine items need an integration host |
| Synthetic app and E2E (T050–T053) | `pytest tests/synth tests/orchestrator`; `pytest -m integration tests/e2e` | Unit tests pass; E2E manual |
| UE adapter (T054–T057) | `pytest tests/adapter_ue`; real-machine `vir m0` | Unit tests pass; real machine manual |
| Wrap-up (T058–T059) | `python tools/acceptance.py` | Pass |

## Quick start

```bash
pip install -e ".[dev]"          # kernel plus pytest, ruff and pygame
pytest -m "not integration"      # all unit tests
vir selftest --seeds 10          # fault-injection self-test
python tools/acceptance.py       # boundary + full unit suite + selftest (30 seeds)
```

Synthetic app (requires a display):

```bash
python tools/synthetic_app/main.py --export-truth runs/truth.json
python tools/synthetic_app/main.py --defect-scale 0.95
```

Evaluate an existing trace offline:

```bash
vir evaluate --trace runs/<run_id> --project projects/synthetic_wall --case P0_front_normal
```

## Documentation map

| Document | Contents |
|---|---|
| [docs/TECH_SPEC.md](docs/TECH_SPEC.md) | Authoritative implementation spec: contracts, geometry, tolerance, A1–A13, degradation matrix |
| [docs/TASKS.md](docs/TASKS.md) | 59 atomic tasks, dependencies, acceptance tests and status |
| [docs/OPERATIONS.md](docs/OPERATIONS.md) | Calibration, probe, tolerance re-derivation, triage and degradation reference |
| [docs/ADAPTER_GUIDE.md](docs/ADAPTER_GUIDE.md) | Switching engine, project or interaction type |
| [docs/plan/](docs/plan/) | Read-only upstream planning documents explaining the rationale |

The frozen source specs (`TECH_SPEC.md`, `TASKS.md` and `docs/plan/`) are retained
unchanged as Chinese reference material. Primary project documentation and all
code are English. Chinese translations of the primary docs live under
`docs/i18n/zh-CN/`.

## Core rules

1. **Trace-first**: record once, evaluate many times; every assertion is a pure function of the trace.
2. **Frozen contracts**: changing Observation or Trace fields requires a schema version bump.
3. **Derived tolerances only**: use the formulas in `vir/tolerance/derive.py`; never hand-edit thresholds.
4. **No engine or OS dependencies in the kernel**: enforced by `tests/test_boundary.py`.
5. **No silent degradation**: SKIPPED, INFEASIBLE and DegradationRecord always reach the report.

## Translations

- [Simplified Chinese](docs/i18n/zh-CN/README.md) — reference translation.
