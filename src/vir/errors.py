"""Framework exception hierarchy shared by all kernel modules."""

from __future__ import annotations


class VirError(Exception):
    """Base class for every framework-raised exception."""


class ContractError(VirError):
    """Raised when data violates a frozen contract."""


class CalibrationError(VirError):
    """Raised when calibration is unsolvable or degenerate."""


class DegradedCapability(VirError):
    """Raised when a capability is unavailable and must be reported explicitly.

    Args:
        code: Stable machine-readable degradation code.
        detail: Human-readable explanation recorded in the report.
    """

    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}" if detail else code)
