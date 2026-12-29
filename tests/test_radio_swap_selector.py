"""COMM SWAP updates the preset selector to the swapped-in frequency, or MAN if unsaved."""

from __future__ import annotations

import asyncio
import struct

from backend.app import CockpitPadHub
from backend.config import Settings
from backend.demo_sim import CockpitDemoSimulator


def _frame(chunks, counter=1):
    parts = [b"\x55\x55\x55\x55"]
    for addr, payload in chunks:
        if len(payload) % 2 == 1:
            payload += b"\x00"
        parts.append(struct.pack("<HH", addr, len(payload)))
        parts.append(payload)
    parts.append(struct.pack("<HHH", 0xFFFE, 2, counter))
    return b"".join(parts)


def test_demo_swap_to_saved_preset_comm1_and_comm2() -> None:
    sim = CockpitDemoSimulator()
    # COMM1 standby starts at CH 3 (270.100 AWACS)
    r = sim.handle_command("radios", "COMM1_SWAP")["radios"]["comm1"]
    assert r["active_freq"] == "270.100"
    assert r["preset"] == 3
    assert r["preset_label"] == "AWACS"
    # COMM2 standby starts at CH 4 (132.450 AWACS)
    r2 = sim.handle_command("radios", "COMM2_SWAP")["radios"]["comm2"]
    assert r2["active_freq"] == "132.450"
    assert r2["preset"] == 4


def test_demo_swap_to_unsaved_frequency_shows_man() -> None:
    sim = CockpitDemoSimulator()
    sim.handle_command("radios", "COMM1_SET_STANDBY", "299.975")
    r = sim.handle_command("radios", "COMM1_SWAP")["radios"]["comm1"]
    assert r["active_freq"] == "299.975"
    assert r["preset"] == "MAN"
    # Swapping back restores the saved preset
    r = sim.handle_command("radios", "COMM1_SWAP")["radios"]["comm1"]
    assert r["active_freq"] == "251.000"
    assert r["preset"] == 1

    sim.handle_command("radios", "COMM2_SET_STANDBY", "123.456")
    r2 = sim.handle_command("radios", "COMM2_SWAP")["radios"]["comm2"]
    assert r2["preset"] == "MAN"
    # Stepping from MAN does not crash
    r2 = sim.handle_command("radios", "COMM2_PRESET_INC")["radios"]["comm2"]
    assert r2["preset"] == 1


def _live(aircraft: bytes):
    hub = CockpitPadHub(Settings(mode="live", multicast_port=0))
    sent = []
    hub.udp.send_command = lambda c, v: sent.append((c, str(v))) or b""  # type: ignore[method-assign]
    hub.udp._handle_datagram(_frame([(0x0000, aircraft)]))
    return hub, sent


def test_live_swap_updates_selector_saved_and_manual() -> None:
    async def run() -> None:
        hub, _ = _live(b"FA-18C_hornet\x00")
        await hub.handle_ws_command("radios", "COMM1_SWAP", None)
        r = hub.get_state()["radios"]["comm1"]
        assert r["active_freq"] == "270.100" and r["preset"] == 3

        hub.demo.handle_command("radios", "COMM2_SET_STANDBY", "123.456")
        await hub.handle_ws_command("radios", "COMM2_SWAP", None)
        r2 = hub.get_state()["radios"]["comm2"]
        assert r2["active_freq"] == "123.456" and r2["preset"] == "MAN"
        await hub.stop()

    asyncio.run(run())


def test_live_manual_channel_readback_shows_man_or_matching_preset() -> None:
    hub, _ = _live(b"FA-18C_hornet\x00")
    # COMM1_CHANNEL_NUMERIC = 22 (M / manual), frequency not in preset list
    hub.udp._handle_datagram(_frame([(0x7404, struct.pack("<HH", 22, 1)), (0x7592, b"299.975")], counter=2))
    r = hub.get_state()["radios"]["comm1"]
    assert r["active_freq"] == "299.975"
    assert r["preset"] == "MAN"

    # Manual channel but the tuned frequency equals saved preset CH 4 (276.500)
    hub.udp._handle_datagram(_frame([(0x7592, b"276.500")], counter=3))
    r = hub.get_state()["radios"]["comm1"]
    assert r["preset"] == 4

    # Preset channel reported by DCS stays authoritative
    hub.udp._handle_datagram(_frame([(0x7404, struct.pack("<H", 7)), (0x7592, b"305.000")], counter=4))
    assert hub.get_state()["radios"]["comm1"]["preset"] == 7
