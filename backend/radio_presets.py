"""Radio preset tables, frequency normalization, and saved server preset profiles."""

from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Any


def normalize_mhz(value: Any) -> str | None:
    """Normalize a radio frequency readout to 'XXX.XXX' MHz, or None if invalid.

    Accepts '251.000', '251000', ' 251.000', '251.00', '30.500'.
    """
    if value is None:
        return None
    text = str(value).replace("\x00", "").strip()
    if not text:
        return None
    if not re.fullmatch(r"[0-9 .]+", text):
        return None
    text = text.replace(" ", "")
    if text.count(".") > 1:
        return None
    if "." in text:
        whole, frac = text.split(".")
        if not whole or not whole.isdigit():
            return None
        if frac and not frac.isdigit():
            return None
        frac = (frac + "000")[:3]
    else:
        if not text.isdigit():
            return None
        if len(text) == 6:
            whole, frac = text[:3], text[3:]
        elif len(text) == 5:
            whole, frac = text[:2], text[2:]
        elif len(text) in (2, 3):
            whole, frac = text, "000"
        else:
            return None
    mhz = int(whole)
    if not (1 <= mhz <= 999):
        return None
    return f"{mhz:03d}.{frac}"


def default_presets(source: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for p in source:
        ch = int(p["ch"])
        out.append({"ch": ch, "freq": str(p["freq"]), "label": str(p["label"]), "learned": False})
    return out


def learned_label(ch: int, freq: str) -> str:
    return f"CH {ch} — {freq}"


class PresetProfileStore:
    """Named server preset profiles persisted as JSON."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()

    def _read(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"profiles": {}}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"profiles": {}}
        if not isinstance(data, dict) or not isinstance(data.get("profiles"), dict):
            return {"profiles": {}}
        return data

    def _write(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)

    def names(self) -> list[str]:
        with self._lock:
            return sorted(self._read()["profiles"].keys(), key=str.lower)

    def get(self, name: str) -> dict[str, Any] | None:
        with self._lock:
            return self._read()["profiles"].get(name)

    def save(self, name: str, comm1: list[dict[str, Any]], comm2: list[dict[str, Any]]) -> None:
        with self._lock:
            data = self._read()
            data["profiles"][name] = {"comm1": comm1, "comm2": comm2}
            self._write(data)

    def delete(self, name: str) -> bool:
        with self._lock:
            data = self._read()
            if name not in data["profiles"]:
                return False
            del data["profiles"][name]
            self._write(data)
            return True
