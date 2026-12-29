"""Tests for Live DCS-BIOS momentary press/release, exact switch mapping, aircraft-scoped decoding, and live state overlay."""

from __future__ import annotations

import asyncio
import struct
from pathlib import Path

import pytest

from backend.app import CockpitPadHub
from backend.config import Settings
from backend.dcs_bios.profiles import ProfileRegistry


def _build_dcs_frame(chunks: list[tuple[int, bytes]], frame_counter: int = 1) -> bytes:
    """Build a valid DCS-BIOS multicast export frame with 0x55555555 sync and 0xFFFE EOF."""
    parts = [b"\x55\x55\x55\x55"]
    for addr, payload in chunks:
        if len(payload) % 2 == 1:
            payload += b"\x00"
        parts.append(struct.pack("<HH", addr, len(payload)))
        parts.append(payload)
    parts.append(struct.pack("<HHH", 0xFFFE, 2, frame_counter))
    return b"".join(parts)


def test_fa18c_exact_value_map_and_live_cycle_toggle() -> None:
    profiles_dir = Path(__file__).resolve().parent.parent / "profiles"
    reg = ProfileRegistry(profiles_dir)

    # Exact DCS-BIOS v0.11.9 FA-18C FLAP_SW mapping: 0=FULL, 1=HALF, 2=AUTO
    assert reg.resolve_command("fa18c", "FLAPS", "FULL") == ("FLAP_SW", "0")
    assert reg.resolve_command("fa18c", "FLAPS", "HALF") == ("FLAP_SW", "1")
    assert reg.resolve_command("fa18c", "FLAPS", "AUTO") == ("FLAP_SW", "2")

    # Live-state cycling when value is None (AUTO=2 -> HALF=1 -> FULL=0 -> AUTO=2)
    assert reg.resolve_command("fa18c", "FLAPS", None, live_values={"FLAP_SW": 2}) == ("FLAP_SW", "1")
    assert reg.resolve_command("fa18c", "FLAPS", None, live_values={"FLAP_SW": 1}) == ("FLAP_SW", "0")
    assert reg.resolve_command("fa18c", "FLAPS", None, live_values={"FLAP_SW": 0}) == ("FLAP_SW", "2")

    # Live-state deterministic 2-pos toggles
    assert reg.resolve_command("fa18c", "MASTER_ARM", None, live_values={"MASTER_ARM_SW": 0}) == ("MASTER_ARM_SW", "1")
    assert reg.resolve_command("fa18c", "MASTER_ARM", None, live_values={"MASTER_ARM_SW": 1}) == ("MASTER_ARM_SW", "0")
    assert reg.resolve_command("fa18c", "GEAR", None, live_values={"GEAR_LEVER": 0}) == ("GEAR_LEVER", "1")
    assert reg.resolve_command("fa18c", "GEAR", None, live_values={"GEAR_LEVER": 1}) == ("GEAR_LEVER", "0")
    assert reg.resolve_command("fa18c", "HOOK", None, live_values={"HOOK_LEVER": 1}) == ("HOOK_LEVER", "0")

    # Explicit value mapping for toggles & ADF
    assert reg.resolve_command("fa18c", "MASTER_ARM", "ARM") == ("MASTER_ARM_SW", "1")
    assert reg.resolve_command("fa18c", "MASTER_ARM", "SAFE") == ("MASTER_ARM_SW", "0")
    assert reg.resolve_command("fa18c", "UFC_ADF", "1") == ("UFC_ADF", "2")
    assert reg.resolve_command("fa18c", "UFC_ADF", "OFF") == ("UFC_ADF", "1")
    assert reg.resolve_command("fa18c", "UFC_ADF", "2") == ("UFC_ADF", "0")

    # Momentary metadata on UFC pushbuttons
    cmd = reg.resolve_command_full("fa18c", "UFC_ILS", None)
    assert cmd is not None
    assert cmd.dcs_id == "UFC_ILS"
    assert cmd.arg == "1"
    assert cmd.momentary is True
    assert cmd.release_arg == "0"


def test_momentary_pushbutton_press_and_async_release() -> None:
    async def _run() -> None:
        hub = CockpitPadHub(Settings(mode="live", multicast_port=0))
        hub.momentary_release_delay = 0.02
        sent: list[tuple[str, str]] = []

        def fake_send(control_id: str, value: object) -> bytes:
            sent.append((control_id, str(value)))
            return f"{control_id} {value}\n".encode()

        hub.udp.send_command = fake_send  # type: ignore[method-assign]

        # Single tap: immediate press (1), followed by automatic release (0)
        await hub.handle_ws_command("fa18c", "UFC_ILS", None)
        assert sent == [("UFC_ILS", "1")]
        await asyncio.sleep(0.05)
        assert sent == [("UFC_ILS", "1"), ("UFC_ILS", "0")]

        # Rapid double-tap cancels first release so button releases cleanly once after second tap
        sent.clear()
        await hub.handle_ws_command("fa18c", "UFC_1", None)
        await asyncio.sleep(0.005)
        await hub.handle_ws_command("fa18c", "UFC_1", None)
        assert sent == [("UFC_1", "1"), ("UFC_1", "1")]
        await asyncio.sleep(0.05)
        assert sent == [("UFC_1", "1"), ("UFC_1", "1"), ("UFC_1", "0")]

        # Non-momentary switch (FLAPS) sends only exact set_state integer, no release
        sent.clear()
        await hub.handle_ws_command("fa18c", "FLAPS", "HALF")
        await asyncio.sleep(0.04)
        assert sent == [("FLAP_SW", "1")]

        await hub.stop()

    asyncio.run(_run())


def test_aircraft_scoped_decoding_and_fa18c_live_overlay() -> None:
    hub = CockpitPadHub(Settings(mode="live", multicast_port=0))

    # Initially only _ACFT_NAME is registered (no cross-aircraft collisions)
    assert list(hub.parser._controls.keys()) == ["_ACFT_NAME"]

    # Feed FA-18C_hornet frame with UFC scratchpad, FLAP_SW=HALF(1), MASTER_ARM_SW=ARM(1),
    # GEAR_LEVER=UP(1), HOOK_LEVER=DOWN(0), MASTER_MODE_AA_LT=1, MASTER_CAUTION_LT=1, FIRE_LEFT_LT=1
    # Addresses verified from DCS-BIOS v0.11.9 FA-18C_hornet.json:
    #   0x7408: FIRE_LEFT_LT (0x40, shift 6), MASTER_CAUTION_LT (0x200, shift 9)
    #   0x740c: MASTER_MODE_AA_LT (0x200, shift 9), MASTER_ARM_SW (0x2000, shift 13)
    #   0x747e: GEAR_LEVER (0x1000, shift 12)
    #   0x7484: FLAP_SW (0x300, shift 8) -> 1 (HALF)
    #   0x74a0: HOOK_LEVER (0x200, shift 9) -> 0 (DOWN)
    #   0x7446: UFC_SCRATCHPAD_NUMBER_DISPLAY (8 bytes)
    frame_fa18 = _build_dcs_frame(
        [
            (0x0000, b"FA-18C_hornet\x00"),
            (0x7408, struct.pack("<H", 0x0040 | 0x0200)),
            (0x740C, struct.pack("<H", 0x0200 | 0x2000)),
            (0x747E, struct.pack("<H", 0x1000)),
            (0x7484, struct.pack("<H", 1 << 8)),
            (0x74A0, struct.pack("<H", 0)),
            (0x7446, b"   74X  "),
        ],
        frame_counter=1,
    )
    hub.udp._handle_datagram(frame_fa18)

    assert hub._active_output_panel == "fa18c"
    assert "DED_LINE_1" not in hub.parser._controls  # F-16C controls NOT registered
    state = hub.get_state()
    fa = state["fa18c"]
    assert fa["flaps"] == "HALF"
    assert fa["master_arm"] == "ARM"
    assert fa["gear"] == "UP"
    assert fa["hook"] == "DOWN"
    assert fa["master_mode"] == "A/A"
    assert fa["alerts"]["master_caution"] is True
    assert fa["alerts"]["fire_l"] is True
    assert fa["scratchpad_num"] == "   74X  "
    assert fa["powered"] is True

    # Generic panel mirrors active aircraft live telemetry
    assert state["generic"]["switches"]["flaps"] == "HALF"
    assert state["generic"]["switches"]["master_arm"] == "ARM"
    assert state["generic"]["switches"]["landing_gear"] == "UP"
    assert state["generic"]["lights"]["master_caution"] is True

    # Switch aircraft to F-16C_50: FA-18C outputs replaced, stale FA-18C live values cleared
    frame_f16 = _build_dcs_frame(
        [
            (0x0000, b"F-16C_50\x00\x00\x00\x00\x00\x00"),
            (0x450A, b"UHF 13  305.00  STPT 1       "),
            (0x4426, struct.pack("<H", 2 << 14)),  # MASTER_ARM_SW = 2 (ARM)
            (0x441C, struct.pack("<H", 1 << 15)),  # GEAR_HANDLE = 1 (DOWN)
            (0x4400, struct.pack("<H", 1 << 7)),   # STORES_CONFIG_SW = 1 (CAT III)
        ],
        frame_counter=2,
    )
    hub.udp._handle_datagram(frame_f16)

    assert hub._active_output_panel == "f16c"
    assert "FLAP_SW" not in hub.parser._controls
    assert "FLAP_SW" not in hub.live_values
    state16 = hub.get_state()
    assert state16["f16c"]["ded_lines"][0].startswith("UHF 13  305.00  STPT 1")
    assert state16["f16c"]["master_arm"] == "ARM"
    assert state16["f16c"]["gear"] == "DOWN"
    assert state16["f16c"]["cat_limiter"] == "CAT III"
