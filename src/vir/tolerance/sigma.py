"""Sigma input model and root-sum-square pixel noise."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class SigmaInputs:
    """Noise components used by the tolerance derivation engine."""

    sigma_det: float = 0.3
    sigma_trk: float = 0.5
    sigma_rnd: float = 0.5
    sigma_q: float = 1.0
    sigma_t: float = 0.005
    alpha: float = 0.001
    beta: float = 0.10

    def to_dict(self) -> dict[str, float]:
        """Return a JSON-friendly snapshot for TraceMeta.sigma_inputs."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SigmaInputs:
        """Rebuild sigma inputs from a stored snapshot."""
        return cls(**data)


def sigma_px(i: SigmaInputs, include_quant: bool) -> float:
    """Root-sum-square pixel sigma, optionally including input quantization."""
    components = [i.sigma_det, i.sigma_trk, i.sigma_rnd]
    if include_quant:
        components.append(i.sigma_q)
    return math.sqrt(sum(component * component for component in components))
