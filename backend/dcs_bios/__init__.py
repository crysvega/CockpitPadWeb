"""DCS-BIOS protocol parser, UDP multicast bridge, and aircraft profiles."""

from .parser import ControlDef, DCSBiosParser
from .profiles import (
    AIRCRAFT_CATALOG,
    AircraftProfile,
    ProfileRegistry,
    ResolvedCommand,
    load_dcs_bios_doc_json,
    resolve_dcs_aircraft_id,
)
from .udp_bridge import DCSBiosUDPBridge, format_dcs_bios_command

__all__ = [
    "AIRCRAFT_CATALOG",
    "AircraftProfile",
    "ControlDef",
    "DCSBiosParser",
    "DCSBiosUDPBridge",
    "ProfileRegistry",
    "ResolvedCommand",
    "format_dcs_bios_command",
    "load_dcs_bios_doc_json",
    "resolve_dcs_aircraft_id",
]
