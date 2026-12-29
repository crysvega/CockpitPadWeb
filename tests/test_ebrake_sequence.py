"""F/A-18C E-brake is a read-only live status indicator."""

from __future__ import annotations

import asyncio
import struct

from backend.app import CockpitPadHub
from backend.config import Settings


def _frame(chunks, counter=1):
    parts = [b"\x55\x55\x55\x55"]
    for addr, payload in chunks:
        if len(payload) % 2 == 1:
            payload += b"\x00"
        parts.append(struct.pack("<HH", addr, len(payload)))
        parts.append(payload)
    parts.append(struct.pack("<HHH", 0xFFFE, 2, counter))
    return b"".join(parts)


def _live():
    hub = CockpitPadHub(Settings(mode="live", multicast_port=0))
    sent = []
    hub.udp.send_command = lambda c, v: sent.append((c, str(v))) or b""  # type: ignore[method-assign]
    hub.udp._handle_datagram(_frame([(0x0000, b"FA-18C_hornet\x00")]))
    return hub, sent


def test_ebrake_command_sends_nothing_in_live_mode() -> None:
    async def run() -> None:
        hub, sent = _live()
        for value in ("PARK", "REL", None):
            await hub.handle_ws_command("fa18c", "E_BRAKE", value)
        assert sent == []
        await hub.stop()

    asyncio.run(run())


def test_ebrake_readback_requires_pulled_handle() -> None:
    hub, _ = _live()
    # Rotated to park but stowed: not engaged.
    hub.udp._handle_datagram(_frame([(0x7484, struct.pack("<H", 1 << 11))], counter=2))
    assert hub.get_state()["fa18c"]["e_brake"] == "REL"
    # Rotated to park and pulled: engaged.
    hub.udp._handle_datagram(_frame([(0x7484, struct.pack("<H", (1 << 11) | (1 << 10)))], counter=3))
    assert hub.get_state()["fa18c"]["e_brake"] == "PARK"
    # Rotation output 2 while pulled out still counts as engaged (observed live).
    hub.udp._handle_datagram(_frame([(0x7484, struct.pack("<H", (2 << 11) | (1 << 10)))], counter=4))
    assert hub.get_state()["fa18c"]["e_brake"] == "PARK"
    # Stowed again.
    hub.udp._handle_datagram(_frame([(0x7484, struct.pack("<H", 2 << 11))], counter=5))
    assert hub.get_state()["fa18c"]["e_brake"] == "REL"


def test_ebrake_removed_from_profile_inputs() -> None:
    import json
    from pathlib import Path

    profile = json.loads((Path(__file__).resolve().parent.parent / "profiles" / "fa18c.json").read_text())
    assert "E_BRAKE" not in profile["inputs"]
