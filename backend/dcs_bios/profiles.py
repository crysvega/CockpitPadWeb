"""JSON-driven DCS-BIOS aircraft profile loader, catalog, and auto-detection."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .parser import ControlDef


AIRCRAFT_CATALOG: list[dict[str, Any]] = [
    {
        "id": "fa18c",
        "name": "F/A-18C Hornet",
        "short_name": "F/A-18C",
        "role": "Multirole Carrier Fighter",
        "dcs_bios_names": ["FA-18C_hornet"],
        "radio_labels": {
            "comm1_title": "COMM 1 — ARC-210",
            "comm1_band": "UHF/VHF",
            "comm2_title": "COMM 2 — ARC-210",
            "comm2_band": "UHF/VHF",
        },
    },
    {
        "id": "f16c",
        "name": "F-16C Viper",
        "short_name": "F-16C",
        "role": "Multirole Fighter",
        "dcs_bios_names": ["F-16C_50"],
        "radio_labels": {
            "comm1_title": "COM 1 — ARC-164",
            "comm1_band": "UHF",
            "comm2_title": "COM 2 — ARC-222",
            "comm2_band": "VHF",
        },
    },
    {
        "id": "a10c",
        "name": "A-10C II Tank Killer",
        "short_name": "A-10C II",
        "role": "Close Air Support",
        "dcs_bios_names": ["A-10C_2", "A-10C"],
        "radio_labels": {
            "comm1_title": "UHF — ARC-164",
            "comm1_band": "UHF",
            "comm2_title": "VHF — ARC-210",
            "comm2_band": "VHF AM/FM",
        },
    },
    {
        "id": "f14b",
        "name": "F-14B Tomcat",
        "short_name": "F-14B",
        "role": "Fleet Defense Interceptor",
        "dcs_bios_names": ["F-14B", "F-14A-135-GR", "F-14A-135-GR-Early"],
        "radio_labels": {
            "comm1_title": "UHF — ARC-159",
            "comm1_band": "UHF",
            "comm2_title": "V/UHF — ARC-182",
            "comm2_band": "VHF/UHF",
        },
    },
    {
        "id": "ah64d",
        "name": "AH-64D Apache",
        "short_name": "AH-64D",
        "role": "Attack Helicopter",
        "dcs_bios_names": ["AH-64D_BLK_II"],
        "radio_labels": {
            "comm1_title": "UHF — ARC-164",
            "comm1_band": "UHF",
            "comm2_title": "VHF — ARC-186",
            "comm2_band": "VHF AM",
        },
    },
    {
        "id": "f15e",
        "name": "F-15E Strike Eagle",
        "short_name": "F-15E",
        "role": "Dual-Role Strike Fighter",
        "dcs_bios_names": ["F-15ESE"],
        "radio_labels": {
            "comm1_title": "COMM 1 — ARC-164",
            "comm1_band": "UHF",
            "comm2_title": "COMM 2 — ARC-210",
            "comm2_band": "UHF/VHF",
        },
    },
    {
        "id": "av8b",
        "name": "AV-8B Harrier",
        "short_name": "AV-8B",
        "role": "V/STOL Attack",
        "dcs_bios_names": ["AV8BNA"],
        "radio_labels": {
            "comm1_title": "COMM 1 — ARC-210",
            "comm1_band": "V/UHF",
            "comm2_title": "COMM 2 — ARC-210",
            "comm2_band": "V/UHF",
        },
    },
    {
        "id": "m2000c",
        "name": "Mirage 2000C",
        "short_name": "M-2000C",
        "role": "Delta-Wing Interceptor",
        "dcs_bios_names": ["M-2000C"],
        "radio_labels": {
            "comm1_title": "V/UHF RED (MAIN)",
            "comm1_band": "V/UHF",
            "comm2_title": "UHF GREEN (AUX)",
            "comm2_band": "UHF",
        },
    },
    {
        "id": "ka50",
        "name": "Ka-50 Black Shark III",
        "short_name": "Ka-50 III",
        "role": "Coaxial Attack Helicopter",
        "dcs_bios_names": ["Ka-50_3", "Ka-50"],
        "radio_labels": {
            "comm1_title": "R-800L1",
            "comm1_band": "VHF/UHF",
            "comm2_title": "R-828",
            "comm2_band": "VHF FM",
        },
    },
    {
        "id": "fc3",
        "name": "FC3 / Su-25T / Su-33",
        "short_name": "FC3 / Su-25T",
        "role": "Flaming Cliffs & Free Modules",
        "dcs_bios_names": [
            "Su-25T",
            "Su-33",
            "F-15C",
            "Su-27",
            "J-11A",
            "MiG-29A",
            "MiG-29S",
            "MiG-29G",
            "A-10A",
            "Su-25",
        ],
        "radio_labels": {
            "comm1_title": "MAIN COMMS",
            "comm1_band": "UHF",
            "comm2_title": "AUX COMMS",
            "comm2_band": "VHF",
        },
    },
    {
        "id": "generic",
        "name": "Generic (Any DCS Module)",
        "short_name": "Generic",
        "role": "Universal Cockpit Controls",
        "dcs_bios_names": [],
        "radio_labels": {
            "comm1_title": "COMM 1",
            "comm1_band": "UHF",
            "comm2_title": "COMM 2",
            "comm2_band": "VHF",
        },
    },
]

_EXACT_DCS_MAP: dict[str, str] = {}
for _entry in AIRCRAFT_CATALOG:
    for _dcs_name in _entry["dcs_bios_names"]:
        _EXACT_DCS_MAP[_dcs_name.lower()] = _entry["id"]

_PREFIX_RULES: list[tuple[str, str]] = [
    ("fa-18c", "fa18c"),
    ("f-16c", "f16c"),
    ("a-10c", "a10c"),
    ("f-14", "f14b"),
    ("ah-64d", "ah64d"),
    ("f-15ese", "f15e"),
    ("f-15e", "f15e"),
    ("av8b", "av8b"),
    ("m-2000c", "m2000c"),
    ("ka-50", "ka50"),
    ("su-25", "fc3"),
    ("su-33", "fc3"),
    ("su-27", "fc3"),
    ("f-15c", "fc3"),
    ("mig-29", "fc3"),
    ("a-10a", "fc3"),
    ("j-11a", "fc3"),
]


def resolve_dcs_aircraft_id(raw_name: str | None) -> str | None:
    """Map a DCS-BIOS _ACFT_NAME string to a CockpitPad aircraft catalog ID.

    Returns None when no aircraft name has been received yet, a matching
    dedicated aircraft ID when recognized, or 'generic' as a graceful fallback
    for any other DCS module.
    """
    if not raw_name:
        return None
    cleaned = raw_name.strip().strip("\x00")
    if not cleaned:
        return None
    lower = cleaned.lower()
    if lower in _EXACT_DCS_MAP:
        return _EXACT_DCS_MAP[lower]
    for prefix, ac_id in _PREFIX_RULES:
        if lower.startswith(prefix):
            return ac_id
    return "generic"


@dataclass(frozen=True)
class ResolvedCommand:
    """Resolved DCS-BIOS command with momentary press/release metadata."""

    dcs_id: str
    arg: str
    momentary: bool = False
    release_arg: str = "0"


@dataclass
class AircraftProfile:
    """Loaded panel/aircraft profile mapping UI controls to DCS-BIOS IDs."""

    name: str
    panel: str
    aircraft_ids: list[str] = field(default_factory=list)
    outputs: list[ControlDef] = field(default_factory=list)
    inputs: dict[str, dict[str, Any]] = field(default_factory=dict)


class ProfileRegistry:
    """Loads CockpitPad Web JSON profiles and resolves commands & telemetry."""

    def __init__(self, profiles_dir: Path) -> None:
        self.profiles_dir = profiles_dir
        self.profiles: dict[str, AircraftProfile] = {}
        self.load_all()

    def load_all(self) -> None:
        self.profiles.clear()
        if not self.profiles_dir.is_dir():
            return
        for path in sorted(self.profiles_dir.glob("*.json")):
            with path.open("r", encoding="utf-8") as f:
                raw = json.load(f)
            outputs = [
                ControlDef(
                    identifier=o["identifier"],
                    control_type=o.get("type", "integer"),
                    address=int(o["address"], 0) if isinstance(o["address"], str) else int(o["address"]),
                    max_length=int(o.get("max_length", 0)),
                    mask=int(o["mask"], 0) if isinstance(o.get("mask", 65535), str) else int(o.get("mask", 65535)),
                    shift_by=int(o.get("shift_by", 0)),
                    max_value=int(o.get("max_value", 65535)),
                    panel=raw.get("panel", path.stem),
                    field=o.get("field", o["identifier"]),
                )
                for o in raw.get("outputs", [])
            ]
            profile = AircraftProfile(
                name=raw.get("name", path.stem),
                panel=raw.get("panel", path.stem),
                aircraft_ids=list(raw.get("aircraft_ids", [])),
                outputs=outputs,
                inputs=dict(raw.get("inputs", {})),
            )
            self.profiles[profile.panel] = profile

    def all_output_controls(self) -> list[ControlDef]:
        controls: list[ControlDef] = []
        for profile in self.profiles.values():
            controls.extend(profile.outputs)
        return controls

    def outputs_for_panel(self, panel: str | None) -> list[ControlDef]:
        """Return output ControlDefs scoped strictly to one aircraft/panel profile."""
        if not panel:
            return []
        profile = self.profiles.get(panel)
        return list(profile.outputs) if profile else []

    def outputs_for_aircraft(self, dcs_aircraft_name: str | None) -> list[ControlDef]:
        """Return output ControlDefs for a detected DCS-BIOS _ACFT_NAME."""
        panel_id = resolve_dcs_aircraft_id(dcs_aircraft_name)
        return self.outputs_for_panel(panel_id)

    def resolve_command_full(
        self,
        panel: str,
        control: str,
        value: Any,
        live_values: dict[str, Any] | None = None,
    ) -> ResolvedCommand | None:
        """Map a UI (panel, control, value) tuple to a ResolvedCommand for DCS-BIOS."""
        profile = self.profiles.get(panel)
        if not profile:
            return None
        spec = profile.inputs.get(control)
        if not spec:
            return None

        dcs_id = str(spec.get("dcs_id", control))
        momentary = bool(spec.get("momentary", False))
        release_arg = str(spec.get("release_arg", "0"))

        if "fixed_arg" in spec:
            return ResolvedCommand(dcs_id=dcs_id, arg=str(spec["fixed_arg"]), momentary=momentary, release_arg=release_arg)

        if value is not None and value != "":
            val_str = str(value)
            value_map = spec.get("value_map")
            if isinstance(value_map, dict):
                if val_str in value_map:
                    val_str = str(value_map[val_str])
                elif val_str.upper() in value_map:
                    val_str = str(value_map[val_str.upper()])
            return ResolvedCommand(dcs_id=dcs_id, arg=val_str, momentary=momentary, release_arg=release_arg)

        # No explicit value supplied: use live DCS state for deterministic toggle/cycle when available
        if live_values and dcs_id in live_values:
            cur = live_values[dcs_id]
            if spec.get("toggle"):
                try:
                    next_val = "0" if int(cur) != 0 else "1"
                    return ResolvedCommand(dcs_id=dcs_id, arg=next_val, momentary=False, release_arg=release_arg)
                except (TypeError, ValueError):
                    pass
            cycle = spec.get("cycle")
            if isinstance(cycle, list) and cycle:
                cycle_strs = [str(x) for x in cycle]
                cur_str = str(cur)
                next_val = cycle_strs[(cycle_strs.index(cur_str) + 1) % len(cycle_strs)] if cur_str in cycle_strs else cycle_strs[0]
                return ResolvedCommand(dcs_id=dcs_id, arg=next_val, momentary=False, release_arg=release_arg)

        return ResolvedCommand(
            dcs_id=dcs_id,
            arg=str(spec.get("default_arg", "TOGGLE")),
            momentary=momentary,
            release_arg=release_arg,
        )

    def resolve_command(
        self,
        panel: str,
        control: str,
        value: Any,
        live_values: dict[str, Any] | None = None,
    ) -> tuple[str, str] | None:
        """Map a UI (panel, control, value) tuple to a DCS-BIOS (control_id, arg) command."""
        resolved = self.resolve_command_full(panel, control, value, live_values=live_values)
        if resolved is None:
            return None
        return resolved.dcs_id, resolved.arg


def load_dcs_bios_doc_json(json_path: Path) -> list[ControlDef]:
    """Parse an official DCS-BIOS doc/json/<Aircraft>.json file into ControlDefs.

    When DCS-BIOS is installed in Saved Games/DCS/Scripts/DCS-BIOS/doc/json,
    this helper can import exact addresses directly from the user's installation.
    """
    with json_path.open("r", encoding="utf-8") as f:
        doc = json.load(f)

    controls: list[ControlDef] = []
    for _category, items in doc.items():
        if not isinstance(items, dict):
            continue
        for ident, meta in items.items():
            if not isinstance(meta, dict):
                continue
            for out in meta.get("outputs", []):
                otype = out.get("type")
                if otype == "string":
                    controls.append(
                        ControlDef(
                            identifier=ident,
                            control_type="string",
                            address=int(out["address"]),
                            max_length=int(out.get("max_length", 1)),
                        )
                    )
                elif otype == "integer":
                    controls.append(
                        ControlDef(
                            identifier=ident,
                            control_type="integer",
                            address=int(out["address"]),
                            mask=int(out.get("mask", 65535)),
                            shift_by=int(out.get("shift_by", 0)),
                            max_value=int(out.get("max_value", 65535)),
                        )
                    )
    return controls
