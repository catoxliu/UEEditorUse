# End-to-end synthetic acceptance (manual)

Requirements: Windows 11, real display, `pip install -e .[win,synth]`.

1. Start the synthetic app with truth export:
   `python tools/synthetic_app/main.py --export-truth runs/truth.json`
2. Calibrate against the wall using the four exported corner pixels in `runs/truth.json`.
3. Run `vir run --project projects/synthetic_wall --case P0_front_normal`.
4. Repeat with `--defect-scale 0.95` (expect A4 FAIL) and `--defect-lag-ms 80`
   (expect A3 FAIL with `delta_ms≈80±15`).

Run only with `VIR_E2E=1 pytest -m integration tests/e2e`.
