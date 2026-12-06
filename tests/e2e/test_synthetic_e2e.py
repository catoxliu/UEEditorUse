"""End-to-end acceptance against the real synthetic app (manual, Windows only)."""

from __future__ import annotations

import os
import sys

import pytest

pytestmark = pytest.mark.integration

ENABLED = os.environ.get("VIR_E2E") == "1"
SKIP_REASON = "set VIR_E2E=1 on a Windows machine with a display to run end-to-end tests"


@pytest.mark.skipif(not (sys.platform == "win32" and ENABLED), reason=SKIP_REASON)
def test_synthetic_app_normal_case_passes() -> None:
    """The P0 synthetic case passes with a real DxcamSource and SendInputDriver."""
    pytest.skip("manual harness: see tests/e2e/README.md")


@pytest.mark.skipif(not (sys.platform == "win32" and ENABLED), reason=SKIP_REASON)
def test_synthetic_app_scale_defect_fails_a4() -> None:
    """--defect-scale 0.95 must fail A4."""
    pytest.skip("manual harness: see tests/e2e/README.md")


@pytest.mark.skipif(not (sys.platform == "win32" and ENABLED), reason=SKIP_REASON)
def test_synthetic_app_lag_defect_fails_a3() -> None:
    """--defect-lag-ms 80 must fail A3 and report delta_ms around 80."""
    pytest.skip("manual harness: see tests/e2e/README.md")
