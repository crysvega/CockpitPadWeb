"""Packaging, frozen-path resolution, and Windows setup script checks."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from backend import config
from backend.config import Settings, get_bundle_root, get_user_data_dir

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8-sig")


# ---------------------------------------------------------------- frozen paths
def test_source_mode_paths_point_to_repo_root(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert config.is_frozen() is False
    assert get_bundle_root() == ROOT
    s = Settings()
    assert s.frontend_dir == ROOT / "frontend"
    assert s.profiles_dir == ROOT / "profiles"
    assert s.radio_presets_path == ROOT / "data" / "radio_presets.json"


def test_frozen_paths_use_meipass_and_exe_folder(monkeypatch, tmp_path):
    bundle = tmp_path / "_MEI12345"
    (bundle / "frontend").mkdir(parents=True)
    (bundle / "profiles").mkdir()
    exe_dir = tmp_path / "app"
    exe_dir.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "CockpitPadWeb.exe"))

    assert config.is_frozen() is True
    assert get_bundle_root() == bundle.resolve()
    s = Settings()
    assert s.frontend_dir == bundle.resolve() / "frontend"
    assert s.profiles_dir == bundle.resolve() / "profiles"
    assert s.scripts_dir == bundle.resolve() / "scripts"
    # Writable data lives next to the executable, never inside the temp bundle.
    assert get_user_data_dir() == exe_dir.resolve() / "data"
    assert s.radio_presets_path == exe_dir.resolve() / "data" / "radio_presets.json"


def test_frozen_falls_back_to_localappdata_when_exe_folder_not_writable(monkeypatch, tmp_path):
    exe_dir = tmp_path / "readonly"
    exe_dir.mkdir()
    local = tmp_path / "LocalAppData"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "_MEI"), raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "CockpitPadWeb.exe"))
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    monkeypatch.setattr(config, "_is_writable_dir", lambda path: False)
    assert get_user_data_dir() == local / "CockpitPadWeb"
    assert Settings().radio_presets_path == local / "CockpitPadWeb" / "radio_presets.json"


def test_explicit_project_root_keeps_data_inside_it_even_when_frozen(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "_MEI"), raising=False)
    s = Settings(project_root=tmp_path / "custom")
    assert s.radio_presets_path == tmp_path / "custom" / "data" / "radio_presets.json"
    s2 = Settings(data_dir=tmp_path / "elsewhere")
    assert s2.radio_presets_path == tmp_path / "elsewhere" / "radio_presets.json"


def test_frozen_preset_store_writes_next_to_exe(monkeypatch, tmp_path):
    from backend.app import CockpitPadHub

    bundle = tmp_path / "_MEI"
    shutil.copytree(ROOT / "profiles", bundle / "profiles")
    exe_dir = tmp_path / "app"
    exe_dir.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "CockpitPadWeb.exe"))
    hub = CockpitPadHub(Settings(mode="demo", multicast_port=0, flight_export_port=0))
    assert sorted(hub.profiles.profiles.keys())
    hub.preset_store.save("Frozen", "251.000", "124.800")
    assert (exe_dir / "data" / "radio_presets.json").is_file()
    assert hub.preset_store.names() == ["Frozen"]


# ---------------------------------------------------------------- packaging files
@pytest.mark.parametrize(
    "rel",
    [
        "install_cockpitpad.bat",
        "start_cockpitpad.bat",
        "start_vr_kneeboard.bat",
        "scripts/setup_windows.ps1",
        "scripts/CockpitPadExport.lua",
        "packaging/cockpitpad.spec",
        "packaging/build_windows_exe.ps1",
        "packaging/setup_dcs_and_firewall.bat",
        "packaging/README-standalone.txt",
    ],
)
def test_packaging_files_exist_and_are_not_empty(rel):
    path = ROOT / rel
    assert path.is_file(), rel
    assert path.stat().st_size > 0, rel


def test_install_bat_calls_setup_script():
    text = _read("install_cockpitpad.bat")
    assert "powershell -NoProfile -ExecutionPolicy Bypass -File" in text
    assert r"scripts\setup_windows.ps1" in text
    assert "pause" in text


def test_start_bat_detects_multiple_python_versions():
    text = _read("start_cockpitpad.bat")
    for v in ("3.12", "3.13", "3.11", "3.10"):
        assert v in text
    assert "install_cockpitpad.bat" in text
    assert "releases/latest" in text


def test_vr_kneeboard_bat_prefers_standalone_exe():
    text = _read("start_vr_kneeboard.bat")
    assert 'if exist "CockpitPadWeb.exe"' in text
    assert text.index('if exist "CockpitPadWeb.exe"') < text.index(".venv\\Scripts\\python.exe")


def test_setup_script_has_required_behaviour():
    text = _read("scripts/setup_windows.ps1")
    for needle in (
        "[switch]$Standalone",
        '"-3.12"',
        '"-3.13"',
        '"-3.11"',
        '"-3.10"',
        "winget install -e --id Python.Python.3.12",
        "https://www.python.org/downloads/",
        "DCS.openbeta",
        "CockpitPadExport.lua",
        r"pcall(function() dofile(lfs.writedir()..[[Scripts\CockpitPadExport.lua]]) end)",
        ".bak",
        "DCS-BIOS",
        "https://github.com/DCS-Skunkworks/dcs-bios/releases",
        "Get-NetFirewallRule -DisplayName $FirewallRuleName",
        '$FirewallRuleName = "CockpitPad Web (TCP 8080)"',
        "-Verb RunAs",
        "CockpitPad Web.lnk",
    ):
        assert needle in text, needle


def test_standalone_setup_bat_uses_standalone_switch():
    text = _read("packaging/setup_dcs_and_firewall.bat")
    assert "-Standalone" in text
    assert r"scripts\setup_windows.ps1" in text


def test_spec_bundles_assets_and_is_onefile():
    text = _read("packaging/cockpitpad.spec")
    assert '"frontend"' in text
    assert '"profiles"' in text
    assert "CockpitPadExport.lua" in text
    assert 'name="CockpitPadWeb"' in text
    assert "a.binaries" in text and "a.datas" in text  # onefile layout
    assert "console=False" in text


def test_requirements_stay_lean():
    assert "pyinstaller" not in (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()


def test_gitignore_excludes_build_outputs():
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for entry in ("build/", "dist/", "release/", "backups/"):
        assert entry in gi


def test_run_py_passes_app_object_without_reload():
    text = _read("run.py")
    assert "uvicorn.run(application" in text
    assert "reload=False" in text
    assert "freeze_support" in text


def test_version_is_0_4_5():
    from fastapi.testclient import TestClient
    from backend.app import create_app

    with TestClient(create_app(Settings(mode="demo", multicast_port=0, flight_export_port=0))) as c:
        assert c.get("/api/status").json()["version"] == "0.4.5"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "## Features in v0.4.5" in readme
    assert "Option 1: Standalone Windows Release (No Python Required)" in readme
    assert "Option 2: From Source" in readme


def _pwsh() -> str | None:
    if sys.platform != "win32":
        return shutil.which("pwsh")
    return shutil.which("powershell") or shutil.which("pwsh")


@pytest.mark.parametrize("rel", ["scripts/setup_windows.ps1", "packaging/build_windows_exe.ps1"])
def test_powershell_scripts_parse(rel):
    exe = _pwsh()
    if not exe:
        pytest.skip("PowerShell not available")
    path = str(ROOT / rel).replace("'", "''")
    cmd = (
        "$t=$null;$e=$null;"
        f"[System.Management.Automation.Language.Parser]::ParseFile('{path}',[ref]$t,[ref]$e) | Out-Null;"
        "if ($e.Count -gt 0) { $e | ForEach-Object { $_.Message }; exit 1 } else { exit 0 }"
    )
    r = subprocess.run([exe, "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr


def _run_setup(exe: str, saved_games: Path, *extra: str) -> subprocess.CompletedProcess:
    args = [
        exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "scripts" / "setup_windows.ps1"),
        "-Standalone", "-NonInteractive", "-SkipFirewall", "-SkipShortcut",
        "-SavedGamesRoot", str(saved_games), *extra,
    ]
    return subprocess.run(args, capture_output=True, text=True, timeout=120)


EXPORT_LINE = r"pcall(function() dofile(lfs.writedir()..[[Scripts\CockpitPadExport.lua]]) end)"


def test_setup_script_installs_lua_idempotently_in_temp_saved_games(tmp_path):
    exe = _pwsh()
    if not exe:
        pytest.skip("PowerShell not available")
    saved = tmp_path / "Saved Games"
    dcs_scripts = saved / "DCS" / "Scripts"
    dcs_scripts.mkdir(parents=True)
    original = "dofile(lfs.writedir()..[[Scripts\\DCS-BIOS\\BIOS.lua]])"  # no trailing newline
    (dcs_scripts / "Export.lua").write_text(original, encoding="utf-8")
    (saved / "DCS.openbeta").mkdir()

    r1 = _run_setup(exe, saved)
    assert r1.returncode == 0, r1.stdout + r1.stderr
    for name in ("DCS", "DCS.openbeta"):
        scripts = saved / name / "Scripts"
        assert (scripts / "CockpitPadExport.lua").read_bytes() == (ROOT / "scripts" / "CockpitPadExport.lua").read_bytes()
        text = (scripts / "Export.lua").read_bytes().decode("utf-8")
        assert text.count("CockpitPadExport.lua") == 1
        assert EXPORT_LINE in text
    text = (dcs_scripts / "Export.lua").read_bytes().decode("utf-8")
    assert text.startswith(original + "\r\n")
    assert "DCS-BIOS\\BIOS.lua" in text
    backups = list(dcs_scripts.glob("Export.lua.*.bak"))
    assert len(backups) == 1
    assert backups[0].read_bytes().decode("utf-8") == original
    assert "DCS-BIOS detected" in r1.stdout
    assert "DCS-BIOS not detected" in r1.stdout  # openbeta has no DCS-BIOS

    r2 = _run_setup(exe, saved)
    assert r2.returncode == 0, r2.stdout + r2.stderr
    text2 = (dcs_scripts / "Export.lua").read_bytes().decode("utf-8")
    assert text2 == text
    assert len(list(dcs_scripts.glob("Export.lua.*.bak"))) == 1
    assert "already loads CockpitPadExport.lua" in r2.stdout


def test_setup_script_handles_missing_dcs_folder(tmp_path):
    exe = _pwsh()
    if not exe:
        pytest.skip("PowerShell not available")
    saved = tmp_path / "Saved Games"
    saved.mkdir()
    r = _run_setup(exe, saved)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "No DCS World" in r.stdout
    assert list(saved.iterdir()) == []
