# Operations manual

[Simplified Chinese reference](i18n/zh-CN/OPERATIONS.md)

## 1. Calibration workflow

1. Prepare `projects/<name>/world.json`: face-local frame, at least four solve
   reference points, at least two holdout points, known edge lengths and optional
   edge `mid` points. `surface_note` is required.
2. Capture a reference frame with the camera fixed; use the median of five frames.
3. Call `vir.geometry.calibrate.build_calibration(world, image, locate_fn, viewport_size, sigma_p)`.
4. Check the output:
   - `validity == "full"` is required for A8–A11;
   - `gate_failures` must be empty;
   - `heldout_residual_px_max < 1.0` and `heldout_residual_world_max_m < 0.005`;
   - `condition_number < 100`.
5. Save the result as `calibration.json` alongside the trace. If its viewport does
   not match the trace, loading reports `calibration_viewport_mismatch` and
   geometry predicates are SKIPPED.

## 2. Input probe workflow

1. Run the Windows platform probe with `vir probe --hwnd <HWND>`; it executes five steps.
2. Steps 3 and 5 pass when displacement exceeds 3 sigma and two repeated
   displacements differ by less than 20%.
3. Wrap the probe with `vir_adapter_ue.input_probe.run_ue_probe(...)` on UE. It adds
   `clock_domain`, `merge_quant{effective_rate_hz, merge_window_ms, nonlinear}` and
   `focus_swallowed`.
4. When `clock_domain != "os_monotonic"`, A3 and A4 are SKIPPED with
   `clock_domain_mismatch`; never guess the mapping.

## 3. Re-deriving tolerances

Re-derive whenever sigma changes due to a render profile, noise floor or DPI change:

```bash
vir derive --project projects/synthetic_wall \
  --calibration runs/<run_id>/calibration.json \
  --sigma-json runs/sigma.json \
  --out tolerances.json
```

- Never edit `tolerances.json` by hand.
- Pixel-domain tau is rounded up to 0.5 px; world-domain tau is not rounded.
- `feasible=false` means `delta_spec < MDR`. Report it normally, raise the case
  verdict to INFEASIBLE and never relax tau.
- Inspect `row.notes` for `geometry_unavailable`, `spec_unconfirmed` and
  `requires_L_ge_30px`.

## 4. Failure triage

Start with `runs/<run_id>/artifacts/`:

| Artifact | Purpose |
|---|---|
| `curves.csv` | Intent and observation trajectories with per-frame residuals |
| `frame_XXXXXX.png` | Failed frame plus or minus five frames; cross is observation, red box is failure |
| `lag.json` | Delta, correlation coefficient and residual p50/p95/max |
| `world.csv` | Inverted world coordinates and increments for world-domain failures |

Triage order:

1. Read the degradation section of `report.md`; rule out missing capability first
   (geometry, input path or clock domain).
2. Use `curves.csv` to distinguish a single-frame spike (A5), a global shift (A3)
   or a gain error (A4).
3. Check whether `lag.json` delta grew abnormally due to input latency or merging.
4. Attribute the defect to the product only after sensor and geometry issues are excluded.

## 5. Degradation quick reference

| Code | Trigger | Disabled predicates |
|---|---|---|
| `no_appearance_keys` | S5 missing | All; execution is refused |
| `no_input_path` | All three S2 paths failed | A1, A3–A10, A13 |
| `geometry_unavailable` | S3 missing or calibration invalid | A8–A11 |
| `spec_unconfirmed` | S4 field is None | A9, A10 |
| `render_nondeterministic` | S1 failed | Re-derive tau |
| `camera_moved` | SSIM < 0.98 | Entire run is invalid |
| `calibration_viewport_mismatch` | Viewport changed | A8–A11 |
| `extrapolated` | Outside the convex hull | That quantitative assertion is SKIPPED |
| `level_c_not_installed` | Detection fell back to level C | Perception unavailable for that handle |

Every code must appear in the `## Degradations` section of `report.md`.
