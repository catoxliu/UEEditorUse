"""UE render-determinism adapter: candidate cvar ini profile or plan B."""

from __future__ import annotations

import re
from pathlib import Path

CANDIDATE_CVARS: list[tuple[str, str]] = [
    ("r.AntiAliasingMethod", "0"),
    ("r.TemporalAA.Upsampling", "0"),
    ("r.ScreenPercentage", "100"),
    ("r.MotionBlurQuality", "0"),
    ("r.DefaultFeature.MotionBlur", "0"),
    ("r.DepthOfFieldQuality", "0"),
    ("r.DefaultFeature.AutoExposure", "0"),
    ("r.DefaultFeature.AmbientOcclusion", "0"),
    ("r.Tonemapper.GrainQuantization", "0"),
    ("r.Lumen.DiffuseIndirect.Allow", "0"),
    ("r.Shadow.Virtual.Enable", "0"),
    ("t.MaxFPS", "60"),
]

SECTION = "[SystemSettings]"


class UeRenderDeterminism:
    """S1 adapter that applies a deterministic cvar profile to an Engine.ini."""

    def __init__(
        self,
        config_path: Path | str,
        mode: str = "ini",
        locked_cvars: set[str] | None = None,
    ) -> None:
        self.config_path = Path(config_path)
        self.mode = mode
        self.locked_cvars = locked_cvars or set()

    def apply(self) -> dict:
        """Apply the selected mode and return the RenderDeterminism protocol dict."""
        if self.mode == "noop":
            return {
                "profile_id": "plan_b_data_driven_noise_floor",
                "active_overrides": [],
                "ignored_overrides": [f"{name}={value}" for name, value in CANDIDATE_CVARS],
                "deterministic_gaps": [
                    "plan_b: rendering is not fixed; sigma_rnd must be measured"
                ],
            }
        if self.mode != "ini":
            raise ValueError(f"unknown render determinism mode {self.mode!r}")
        return self._apply_ini()

    def _read_lines(self) -> list[str]:
        if not self.config_path.exists():
            return []
        return self.config_path.read_text(encoding="utf-8").splitlines()

    def _locked_from_file(self, lines: list[str]) -> set[str]:
        locked = set(self.locked_cvars)
        pattern = re.compile(r"^\s*;\s*locked:\s*(\S+)", re.IGNORECASE)
        for line in lines:
            match = pattern.match(line)
            if match:
                locked.add(match.group(1))
        return locked

    def _apply_ini(self) -> dict:
        lines = self._read_lines()
        locked = self._locked_from_file(lines)
        if SECTION not in lines:
            lines.append(SECTION)
        section_index = lines.index(SECTION)
        active: list[str] = []
        ignored: list[str] = []
        for name, value in CANDIDATE_CVARS:
            entry = f"{name}={value}"
            if name in locked:
                ignored.append(entry)
                continue
            pattern = re.compile(rf"^\s*{re.escape(name)}\s*=")
            replaced = False
            for index in range(section_index + 1, len(lines)):
                if lines[index].strip().startswith("["):
                    break
                if pattern.match(lines[index]):
                    lines[index] = entry
                    replaced = True
                    break
            if not replaced:
                lines.insert(section_index + 1, entry)
                section_index += 1
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        written = self.config_path.read_text(encoding="utf-8")
        for name, value in CANDIDATE_CVARS:
            entry = f"{name}={value}"
            if name in locked:
                continue
            if re.search(rf"^\s*{re.escape(name)}\s*=\s*{re.escape(value)}\s*$", written, re.M):
                active.append(entry)
            else:
                ignored.append(entry)
        gaps = []
        if ignored:
            gaps.append("ignored_overrides_present")
        return {
            "profile_id": "ue_ini_deterministic_v1",
            "active_overrides": active,
            "ignored_overrides": ignored,
            "deterministic_gaps": gaps,
        }
