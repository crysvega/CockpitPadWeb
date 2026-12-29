"""Runtime configuration and LAN / DCS-BIOS detection helpers."""

from __future__ import annotations

import os
import socket
from dataclasses import dataclass, field
from pathlib import Path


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
    project_root: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent)

    @property
    def frontend_dir(self) -> Path:
        return self.project_root / "frontend"

    @property
    def profiles_dir(self) -> Path:
        return self.project_root / "profiles"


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
