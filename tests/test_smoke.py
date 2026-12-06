"""Smoke tests for package import and exception hierarchy."""

import vir
from vir.errors import CalibrationError, ContractError, DegradedCapability, VirError


def test_import_vir() -> None:
    """The kernel package imports without Windows, display, or engine post-install."""
    assert vir.__version__


def test_exception_hierarchy() -> None:
    """All framework exceptions derive from VirError."""
    for exc_type in (ContractError, CalibrationError, DegradedCapability):
        assert issubclass(exc_type, VirError)
    assert issubclass(VirError, Exception)


def test_degraded_capability_carries_code_and_detail() -> None:
    """DegradedCapability exposes its stable code and detail."""
    exc = DegradedCapability("level_c_not_installed", "L6 is optional")
    assert exc.code == "level_c_not_installed"
    assert exc.detail == "L6 is optional"
