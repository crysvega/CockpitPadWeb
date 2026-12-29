"""Live COMM SWAP / direct frequency entry must tune the aircraft radio in DCS."""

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


def _live(aircraft: bytes):
    hub = CockpitPadHub(Settings(mode="live", multicast_port=0))
    sent: list[tuple[str, str]] = []
    hub.udp.send_command = lambda c, v: sent.append((c, str(v))) or b""  # type: ignore[method-assign]
    hub.udp._handle_datagram(_frame([(0x0000, aircraft)]))
    hub.ufc_press_s = 0.0
    hub.ufc_gap_s = 0.0
    hub.radio_step_delay = 0.0
    hub.ufc_channel_settle_s = 0.0
    return hub, sent


def _pulses(ids):
    out = []
    for i in ids:
        out.append((i, "1"))
        out.append((i, "0"))
    return out


async def _drain(hub, unit):
    task = hub._radio_tune_tasks.get(unit) or hub._radio_step_tasks.get(unit)
    if task is not None:
        await task


def test_live_swap_to_saved_preset_steps_fa18c_channel() -> None:
    async def run() -> None:
        hub, sent = _live(b"FA-18C_hornet\x00")
        # COMM1 currently on channel 1; standby is CH 3 (270.100)
        hub.live_values["COMM1_CHANNEL_NUMERIC"] = 1
        await hub.handle_ws_command("radios", "COMM1_SWAP", None)
        await _drain(hub, "comm1")
        assert sent == [("UFC_COMM1_CHANNEL_SELECT", "INC"), ("UFC_COMM1_CHANNEL_SELECT", "INC")]

        sent.clear()
        hub.live_values["COMM2_CHANNEL_NUMERIC"] = 6
        await hub.handle_ws_command("radios", "COMM2_SWAP", None)
        await _drain(hub, "comm2")
        # COMM2 standby is CH 4
        assert sent == [("UFC_COMM2_CHANNEL_SELECT", "DEC"), ("UFC_COMM2_CHANNEL_SELECT", "DEC")]
        await hub.stop()

    asyncio.run(run())


def test_live_swap_to_saved_preset_sets_f16c_channel() -> None:
    async def run() -> None:
        hub, sent = _live(b"F-16C_50\x00")
        await hub.handle_ws_command("radios", "COMM1_SWAP", None)
        assert sent == [("UHF_CHAN_KNB", "2")]  # CH 3, set_offset -1
        await hub.stop()

    asyncio.run(run())


def test_live_swap_to_manual_frequency_runs_fa18c_ufc_macro() -> None:
    async def run() -> None:
        hub, sent = _live(b"FA-18C_hornet\x00")
        hub.demo.handle_command("radios", "COMM1_SET_STANDBY", "299.975")
        hub.live_values["COMM1_CHANNEL_NUMERIC"] = 20
        await hub.handle_ws_command("radios", "COMM1_SWAP", None)
        await _drain(hub, "comm1")
        expected = [("UFC_COMM1_CHANNEL_SELECT", "INC"), ("UFC_COMM1_CHANNEL_SELECT", "INC")]
        expected += _pulses(["UFC_COMM1_PULL", "UFC_CLR", "UFC_2", "UFC_9", "UFC_9", "UFC_9", "UFC_7", "UFC_5", "UFC_ENT"])
        assert sent == expected

        sent.clear()
        hub.demo.handle_command("radios", "COMM2_SET_STANDBY", "123.456")
        hub.live_values["COMM2_CHANNEL_NUMERIC"] = 22  # already M
        await hub.handle_ws_command("radios", "COMM2_SWAP", None)
        await _drain(hub, "comm2")
        expected = _pulses(["UFC_COMM2_PULL", "UFC_CLR", "UFC_1", "UFC_2", "UFC_3", "UFC_4", "UFC_5", "UFC_6", "UFC_ENT"])
        assert sent == expected
        await hub.stop()

    asyncio.run(run())


def test_live_direct_frequency_entry_uses_same_fa18c_macro() -> None:
    async def run() -> None:
        hub, sent = _live(b"FA-18C_hornet\x00")
        hub.live_values["COMM1_CHANNEL_NUMERIC"] = 22
        await hub.handle_ws_command("radios", "COMM1_FREQ", "299.975")
        await _drain(hub, "comm1")
        assert sent == _pulses(["UFC_COMM1_PULL", "UFC_CLR", "UFC_2", "UFC_9", "UFC_9", "UFC_9", "UFC_7", "UFC_5", "UFC_ENT"])
        await hub.stop()

    asyncio.run(run())


def test_live_manual_swap_on_f16c_sets_radio_frequency_string() -> None:
    async def run() -> None:
        hub, sent = _live(b"F-16C_50\x00")
        hub.demo.handle_command("radios", "COMM1_SET_STANDBY", "299.975")
        await hub.handle_ws_command("radios", "COMM1_SWAP", None)
        assert sent == [("UHF_RADIO", "299.975")]
        await hub.stop()

    asyncio.run(run())


def test_new_swap_cancels_in_flight_ufc_sequence() -> None:
    async def run() -> None:
        hub, sent = _live(b"FA-18C_hornet\x00")
        hub.ufc_press_s = 0.05
        hub.ufc_gap_s = 0.05
        hub.demo.handle_command("radios", "COMM1_SET_STANDBY", "299.975")
        hub.live_values["COMM1_CHANNEL_NUMERIC"] = 22
        await hub.handle_ws_command("radios", "COMM1_SWAP", None)
        first = hub._radio_tune_tasks["comm1"]
        await asyncio.sleep(0.02)
        # Swap back: standby is now the previous active 251.000, which is preset CH 1.
        await hub.handle_ws_command("radios", "COMM1_SWAP", None)
        await asyncio.sleep(0.2)
        assert first.done()
        # After cancellation no further UFC keypad presses from the first sequence.
        keypad = [c for c in sent if c[0].startswith("UFC_") and c[0] not in ("UFC_COMM1_PULL",)]
        assert ("UFC_3", "1") not in keypad
        assert ("UFC_ENT", "1") not in keypad
        await hub.stop()

    asyncio.run(run())
