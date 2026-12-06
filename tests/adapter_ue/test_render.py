"""Acceptance tests for the UE render determinism adapter."""

from pathlib import Path

from vir_adapter_ue.render import UeRenderDeterminism


def test_ini_written_and_readback(tmp_path: Path) -> None:
    """Ini mode writes cvars and confirms them by reading back."""
    ini = tmp_path / "Engine.ini"
    result = UeRenderDeterminism(ini, mode="ini").apply()
    text = ini.read_text(encoding="utf-8")
    assert "[SystemSettings]" in text
    assert "r.AntiAliasingMethod=0" in result["active_overrides"]
    assert "t.MaxFPS=60" in result["active_overrides"]
    assert result["ignored_overrides"] == []


def test_locked_cvar_goes_to_ignored(tmp_path: Path) -> None:
    """A locked cvar is recorded as ignored, never claimed active."""
    ini = tmp_path / "Engine.ini"
    adapter = UeRenderDeterminism(ini, mode="ini", locked_cvars={"r.Lumen.DiffuseIndirect.Allow"})
    result = adapter.apply()
    assert "r.Lumen.DiffuseIndirect.Allow=0" in result["ignored_overrides"]
    assert all("r.Lumen" not in entry for entry in result["active_overrides"])


def test_noop_mode_returns_plan_b_degradation() -> None:
    """Noop mode returns the plan-B declaration."""
    result = UeRenderDeterminism("unused.ini", mode="noop").apply()
    assert result["profile_id"].startswith("plan_b")
    assert result["deterministic_gaps"]


def test_no_judgment_logic() -> None:
    """The adapter reports overrides; it never judges sigma or pass/fail."""
    result = UeRenderDeterminism("unused.ini", mode="noop").apply()
    assert "sigma_rnd" not in result
    assert "passed" not in result
