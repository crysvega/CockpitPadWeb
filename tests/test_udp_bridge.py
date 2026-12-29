"""Tests for DCS-BIOS UDP command formatting, profile resolution, and bridge datagram handling."""

from __future__ import annotations

import struct
from pathlib import Path

import pytest

from backend.dcs_bios.parser import DCSBiosParser
from backend.dcs_bios.profiles import ProfileRegistry
from backend.dcs_bios.udp_bridge import DCSBiosUDPBridge, format_dcs_bios_command


def test_format_dcs_bios_command() -> None:
    assert format_dcs_bios_command("UFC_1", 1) == b"UFC_1 1\n"
    assert format_dcs_bios_command("UFC_COMM1_CHANNEL_SELECT", "INC") == b"UFC_COMM1_CHANNEL_SELECT INC\n"
    with pytest.raises(ValueError):
        format_dcs_bios_command("   ", 1)


def test_profile_registry_resolution() -> None:
    profiles_dir = Path(__file__).resolve().parent.parent / "profiles"
    reg = ProfileRegistry(profiles_dir)
    assert set(reg.profiles.keys()) == {"fa18c", "f16c", "a10c", "f14b", "ah64d", "f15e", "av8b", "m2000c", "ka50", "fc3", "radios", "generic"}

    assert reg.resolve_command("fa18c", "UFC_COMM1_INC", None) == ("UFC_COMM1_CHANNEL_SELECT", "INC")
    assert reg.resolve_command("f16c", "ICP_DCS_RTN", None) == ("ICP_DATA_RTN_SEQ_SW", "0")
    assert reg.resolve_command("generic", "MASTER_ARM", None) == ("MASTER_ARM_SW", "TOGGLE")


def test_bridge_datagram_updates_aircraft_and_packet_count() -> None:
    received: list[dict] = []
    parser = DCSBiosParser()
    bridge = DCSBiosUDPBridge(parser=parser, on_changes=received.append)

    pkt = b"\x55\x55\x55\x55" + struct.pack("<HH", 0x0000, 8) + b"F-16C_50" + struct.pack("<HHH", 0xFFFE, 2, 1)
    bridge._handle_datagram(pkt)

    assert bridge.packet_count == 1
    assert bridge.is_receiving_live_data is True
    assert bridge.active_aircraft == "F-16C_50"
    assert received and received[-1]["_ACFT_NAME"] == "F-16C_50"
