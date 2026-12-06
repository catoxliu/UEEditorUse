# Adapter guide

## 1. Switching engines

1. Rewrite S1: implement the engine-specific deterministic render switches and
   report `ignored_overrides` honestly.
2. Rewrite S2: implement input injection and the five-step probe; declare
   `clock_domain`.
3. Reuse the S3/S4/S5 contracts unchanged; only provide new data.
4. Re-run the M0 16-item checklist (especially the six hidden-engine dependencies).
5. Re-derive tolerances because `sigma_px` changed.

## 2. Switching projects (same engine)

1. Replace S3 world data (new face and reference points).
2. Replace S4 specs (limits, drag axis, Δ_spec).
3. Replace S5 appearance keys (four states per handle).
4. Re-derive tolerances; `feasible` may flip.
5. Re-run M0 item 15 (spec clarification).

## 3. Switching interaction type (drag → resize)

1. Add predicates; reuse the statistics/tolerance framework.
2. If intent cannot be expressed as `(t,x,y,button)`, extend the intent
   contract and bump `SCHEMA_VERSION`.
3. Re-derive tolerances for the new predicate sigma model.

Kernel changes are only allowed for a new interaction type; engine/project
changes belong to adapters and data.
