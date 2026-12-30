"""Runtime configuration and LAN / DCS-BIOS detection helpers."""

from __future__ import annotations

import os
import socket
import sys
from dataclasses import dataclass, field
from pathlib import Path


def is_frozen() -> bool:
    """True when running inside a PyInstaller (or similar) frozen executable."""
    return bool(getattr(sys, "frozen", False))


def get_bundle_root() -> Path:
    """Directory that holds the read-only bundled assets (frontend/, profiles/, scripts/).

    Source checkout: the repository root. Frozen one-file executable: the temporary
    extraction directory exposed by PyInstaller as ``sys._MEIPASS``.
    """
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass).resolve()
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _is_writable_dir(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def get_user_data_dir(bundle_root: Path | None = None) -> Path:
    """Directory for writable runtime files (saved radio preset profiles).

    Source checkout: `<repo>/data`. Frozen executable: `data/` next to the .exe,
    falling back to `%LOCALAPPDATA%\\CockpitPadWeb` (or `~/.cockpitpadweb`) when the
    executable folder is not writable.
    """
    root = bundle_root if bundle_root is not None else get_bundle_root()
    if not is_frozen():
        return root / "data"

    exe_dir = Path(sys.executable).resolve().parent
    candidate = exe_dir / "data"
    if _is_writable_dir(candidate):
        return candidate

    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        return Path(local_appdata) / "CockpitPadWeb"
    return Path.home() / ".cockpitpadweb"


@dataclass
class Settings:
    host: str = "0.0.0.0"
    port: int = 8080
    mode: str = "live"  # "demo" or "live" (default: live; use --mode demo for offline demo)
    multicast_group: str = "239.255.50.10"
    multicast_port: int = 5010
    dcs_cmd_host: str = "127.0.0.1"
    dcs_cmd_port: int = 7778
    flight_export_host: str = "127.0.0.1"
    flight_export_port: int = 5012
    project_root: Path = field(default_factory=get_bundle_root)
    # Optional override for writable runtime data. When None it is derived from
    # project_root (tests that point project_root at tmp_path keep working) or,
    # in a frozen build using the default bundle root, from get_user_data_dir().
    data_dir: Path | None = None

    @property
    def frontend_dir(self) -> Path:
        return self.project_root / "frontend"

    @property
    def profiles_dir(self) -> Path:
        return self.project_root / "profiles"

    @property
    def scripts_dir(self) -> Path:
        return self.project_root / "scripts"

    @property
    def writable_data_dir(self) -> Path:
        if self.data_dir is not None:
            return Path(self.data_dir)
        if is_frozen() and Path(self.project_root) == get_bundle_root():
            return get_user_data_dir()
        return Path(self.project_root) / "data"

    @property
    def radio_presets_path(self) -> Path:
        return self.writable_data_dir / "radio_presets.json"


def get_lan_ipv4_addresses() -> list[str]:
    """Return non-loopback IPv4 addresses for LAN access from tablets/phones."""
    ips: list[str] = []

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127.") and not ip.startswith("169.254."):
                ips.append(ip)
    except OSError:
        pass

    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if (
                ip
                and ip not in ips
                and not ip.startswith("127.")
                and not ip.startswith("169.254.")
            ):
                ips.append(ip)
    except OSError:
        pass

    return ips


def detect_dcs_bios_installation() -> dict[str, object]:
    """Inspect standard DCS Saved Games directories for a DCS-BIOS installation."""
    user_profile = os.environ.get("USERPROFILE") or str(Path.home())
    saved_games = Path(user_profile) / "Saved Games"
    candidates = [
        saved_games / "DCS" / "Scripts" / "DCS-BIOS",
        saved_games / "DCS.openbeta" / "Scripts" / "DCS-BIOS",
    ]
    for path in candidates:
        if path.is_dir():
            doc_json = path / "doc" / "json"
            json_files = (
                sorted(p.name for p in doc_json.glob("*.json"))
                if doc_json.is_dir()
                else []
            )
            return {
                "installed": True,
                "path": str(path),
                "doc_json_path": str(doc_json) if doc_json.is_dir() else None,
                "module_count": len(json_files),
                "modules": json_files,
            }

    return {
        "installed": False,
        "path": None,
        "doc_json_path": None,
        "module_count": 0,
        "modules": [],
    }
