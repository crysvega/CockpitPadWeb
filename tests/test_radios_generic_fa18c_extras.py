"""Radio volume/preset live routing, Switches & Lights live mapping, and F/A-18C cockpit extras."""

from __future__ import annotations

import asyncio
import struct
from pathlib import Path

import pytest

from backend.app import CockpitPadHub
from backend.config import Settings
from backend.demo_sim import CockpitDemoSimulator
from backend.dcs_bios.profiles import ProfileRegistry
from backend.radio_controls import pct_to_pot, pot_to_pct, radio_map_for

PROFILES = Path(__file__).resolve().parent.parent / "profiles"


def _frame(chunks: list[tuple[int, bytes]], counter: int = 1) -> bytes:
    parts = [b"\x55\x55\x55\x55"]
    for addr, payload in chunks:
        if len(payload) % 2 == 1:
            payload += b"\x00"
        parts.append(struct.pack("<HH", addr, len(payload)))
        parts.append(payload)
    parts.append(struct.pack("<HHH", 0xFFFE, 2, counter))
    return b"".join(parts)


def _live_hub(aircraft: bytes) -> tuple[CockpitPadHub, list[tuple[str, str]]]:
    hub = CockpitPadHub(Settings(mode="live", multicast_port=0))
    sent: list[tuple[str, str]] = []

    def fake_send(control_id: str, value: object) -> bytes:
        sent.append((control_id, str(value)))
        return b""

    hub.udp.send_command = fake_send  # type: ignore[method-assign]
    hub.udp._handle_datagram(_frame([(0x0000, aircraft)]))
    return hub, sent


def test_volume_scaling_helpers() -> None:
    assert pct_to_pot(0) == 0
    assert pct_to_pot(50) == 32768
    assert pct_to_pot(100) == 65535
    assert pct_to_pot(80) == 52428
    assert pot_to_pct(0) == 0
    assert pot_to_pct(65535) == 100
    assert pot_to_pct(32768) == 50
    assert pot_to_pct(52428) == 80


async def _volume_case(aircraft: bytes, c1: str, c2: str) -> None:
    hub, sent = _live_hub(aircraft)
    await hub.handle_ws_command("radios", "COMM1_VOL", 80)
    await hub.handle_ws_command("radios", "COMM2_VOL", 25)
    await hub.handle_ws_command("radios", "COMM1_VOL", 100)
    await hub.handle_ws_command("radios", "COMM2_VOL", 0)
    assert sent == [(c1, "52428"), (c2, "16384"), (c1, "65535"), (c2, "0")]
    await hub.stop()


def test_live_volume_scaled_for_fa18c() -> None:
    asyncio.run(_volume_case(b"FA-18C_hornet\x00", "UFC_COMM1_VOL", "UFC_COMM2_VOL"))


def test_live_volume_scaled_for_f16c_aircraft_aware() -> None:
    asyncio.run(_volume_case(b"F-16C_50\x00", "UHF_VOL_KNB", "COMM2_PWR_KNB"))


async def _other_aircraft_volume() -> None:
    cases = {
        b"A-10C_2\x00": ("UHF_VOL", "VHFAM_VOL"),
        b"F-14B\x00": ("PLT_UHF1_VOL", "PLT_VUHF_VOL"),
        b"AH-64D_BLK_II\x00": ("PLT_COM_UHF_VOL", "PLT_COM_VHF_VOL"),
        b"F-15ESE\x00": ("F_UFC_COM1_VOL", "F_UFC_COM2_VOL"),
        b"AV8BNA\x00": ("UFC_COM1_VOL", "UFC_COM2_VOL"),
        b"M-2000C\x00": ("VUHF_RADIO_VOL_KNOB", "UHF_RADIO_VOL_KNOB"),
        b"Ka-50_3\x00": (None, "R828_VOLUME"),
    }
    for aircraft, (c1, c2) in cases.items():
        hub, sent = _live_hub(aircraft)
        await hub.handle_ws_command("radios", "COMM1_VOL", 60)
        await hub.handle_ws_command("radios", "COMM2_VOL", 60)
        expected = []
        if c1:
            expected.append((c1, str(pct_to_pot(60))))
        expected.append((c2, str(pct_to_pot(60))))
        assert sent == expected, aircraft
        await hub.stop()


def test_live_volume_other_aircraft() -> None:
    asyncio.run(_other_aircraft_volume())


def test_fa18c_live_volume_and_channel_readback_overlay() -> None:
    hub, _ = _live_hub(b"FA-18C_hornet\x00")
    # UFC_COMM1_VOL 0x741A = 52428 (~80%), UFC_COMM2_VOL 0x741C = 16384 (25%)
    # COMM1_CHANNEL_NUMERIC 0x7404 = 7, COMM2_CHANNEL_NUMERIC 0x7406 = 12
    # COMM1 freq 0x7592, COMM2 freq 0x759A
    hub.udp._handle_datagram(
        _frame(
            [
                (0x741A, struct.pack("<HH", 52428, 16384)),
                (0x7404, struct.pack("<HH", 7, 12)),
                (0x7592, b"305.000"),
                (0x759A, b"124.200"),
            ],
            counter=2,
        )
    )
    radios = hub.get_state()["radios"]
    assert radios["comm1"]["volume"] == 80
    assert radios["comm2"]["volume"] == 25
    assert radios["comm1"]["preset"] == 7
    assert radios["comm1"]["preset_label"] == "CH 7 — 305.000"
    assert radios["comm2"]["preset"] == 12
    assert radios["comm1"]["active_freq"] == "305.000"
    assert radios["comm2"]["active_freq"] == "124.200"
    assert "UFC_COMM1_VOL" in hub.parser._controls


def test_f16c_live_volume_and_channel_readback_overlay() -> None:
    hub, _ = _live_hub(b"F-16C_50\x00")
    hub.udp._handle_datagram(
        _frame(
            [
                (0x444E, struct.pack("<H", 65535)),   # UHF_VOL_KNB
                (0x443A, struct.pack("<H", 32768)),   # COMM2_PWR_KNB
                (0x45B0, b"13"),                      # UHF_CHAN_DISP
                (0x45C8, b"305.000"),                 # UHF_RADIO
                (0x45D0, b"127.500"),                 # VHF_RADIO
            ],
            counter=2,
        )
    )
    radios = hub.get_state()["radios"]
    assert radios["comm1"]["volume"] == 100
    assert radios["comm2"]["volume"] == 50
    assert radios["comm1"]["preset"] == 13
    assert radios["comm1"]["active_freq"] == "305.000"
    assert radios["comm2"]["active_freq"] == "127.500"
    # F/A-18C radio outputs are not registered while F-16C is active
    assert "UFC_COMM1_VOL" not in hub.parser._controls


async def _preset_select() -> None:
    hub, sent = _live_hub(b"FA-18C_hornet\x00")
    hub.radio_step_delay = 0.001
    hub.udp._handle_datagram(_frame([(0x7404, struct.pack("<HH", 3, 1))], counter=2))
    assert hub.get_state()["radios"]["comm1"]["preset"] == 3
    await hub.handle_ws_command("radios", "COMM1_PRESET_SELECT", 6)
    await asyncio.sleep(0.05)
    assert sent == [("UFC_COMM1_CHANNEL_SELECT", "INC")] * 3
    # Optimistic preset stays at 6 while DCS still reports 3 (no snap-back)
    assert hub.get_state()["radios"]["comm1"]["preset"] == 6
    await hub.handle_ws_command("radios", "COMM1_PRESET_DEC", None)
    assert sent[-1] == ("UFC_COMM1_CHANNEL_SELECT", "DEC")
    await hub.stop()

    hub, sent = _live_hub(b"F-16C_50\x00")
    await hub.handle_ws_command("radios", "COMM1_PRESET_SELECT", 13)
    assert hub.get_state()["radios"]["comm1"]["preset"] == 13
    await hub.handle_ws_command("radios", "COMM1_PRESET_INC", None)
    assert sent == [("UHF_CHAN_KNB", "12"), ("UHF_CHAN_KNB", "INC")]
    assert hub.get_state()["radios"]["comm1"]["preset"] == 14
    await hub.stop()


def test_live_preset_dropdown_selection() -> None:
    asyncio.run(_preset_select())


def test_demo_radio_volume_and_preset_selection() -> None:
    sim = CockpitDemoSimulator()
    sim.handle_command("radios", "COMM1_VOL", 33)
    sim.handle_command("radios", "COMM2_VOL", 91)
    sim.handle_command("radios", "COMM1_PRESET_SELECT", 8)
    sim.handle_command("radios", "COMM2_PRESET_SELECT", 15)
    r = sim.snapshot()["radios"]
    assert r["comm1"]["volume"] == 33
    assert r["comm2"]["volume"] == 91
    assert r["comm1"]["preset"] == 8
    assert r["comm1"]["active_freq"] == "295.000"
    assert r["comm2"]["preset"] == 15

    hub = CockpitPadHub(Settings(mode="demo", multicast_port=0))

    async def run() -> None:
        await hub.handle_ws_command("radios", "COMM2_PRESET_SELECT", 4)
        await hub.handle_ws_command("radios", "COMM1_VOL", 12)

    asyncio.run(run())
    st = hub.get_state()["radios"]
    assert st["comm2"]["preset"] == 4
    assert st["comm1"]["volume"] == 12


def test_generic_profile_fa18c_mappings() -> None:
    reg = ProfileRegistry(PROFILES)
    assert reg.resolve_command("generic", "FLAPS", None, live_values={"FLAP_SW": 2}) == ("FLAP_SW", "1")
    assert reg.resolve_command("generic", "FLAPS", "FULL") == ("FLAP_SW", "0")
    assert reg.resolve_command("generic", "CANOPY", "OPEN") == ("CANOPY_SW", "2")
    assert reg.resolve_command("generic", "CANOPY", "CLOSED") == ("CANOPY_SW", "0")
    lamp = reg.resolve_command_full("generic", "LAMP_TEST", None)
    assert lamp is not None and lamp.momentary and lamp.dcs_id == "LIGHTS_TEST_SW"
    mc = reg.resolve_command_full("generic", "MASTER_CAUTION_RESET", None)
    assert mc is not None and mc.momentary


async def _generic_live() -> None:
    hub, sent = _live_hub(b"FA-18C_hornet\x00")
    hub.momentary_release_delay = 0.01
    hub.canopy_close_hold_s = 0.02
    # FLAP_SW AUTO (2) at 0x7484 bits 8-9, canopy closed
    hub.udp._handle_datagram(_frame([(0x7484, struct.pack("<H", 2 << 8)), (0x7552, struct.pack("<H", 0))], counter=2))
    await hub.handle_ws_command("generic", "FLAPS", None)
    assert sent[-1] == ("FLAP_SW", "1")  # AUTO -> HALF
    hub.udp._handle_datagram(_frame([(0x7484, struct.pack("<H", 1 << 8))], counter=3))
    hub._pending.clear()
    await hub.handle_ws_command("generic", "FLAPS", None)
    assert sent[-1] == ("FLAP_SW", "0")  # HALF -> FULL

    sent.clear()
    await hub.handle_ws_command("generic", "CANOPY", None)
    assert sent == [("CANOPY_SW", "2")]  # closed -> OPEN
    hub.udp._handle_datagram(_frame([(0x7552, struct.pack("<H", 65535))], counter=4))
    hub._pending.clear()
    assert hub.get_state()["generic"]["switches"]["canopy"] == "OPEN"
    sent.clear()
    await hub.handle_ws_command("generic", "CANOPY", None)
    assert sent == [("CANOPY_SW", "0")]  # open -> CLOSE
    await asyncio.sleep(0.05)
    assert sent == [("CANOPY_SW", "0"), ("CANOPY_SW", "1")]  # then HOLD

    sent.clear()
    await hub.handle_ws_command("generic", "LAMP_TEST", None)
    await asyncio.sleep(0.03)
    assert sent == [("LIGHTS_TEST_SW", "1"), ("LIGHTS_TEST_SW", "0")]

    # Readback of remaining generic switches
    hub.udp._handle_datagram(
        _frame(
            [
                (0x74B4, struct.pack("<H", 0x100)),          # FUEL_DUMP_SW on
                (0x74C2, struct.pack("<H", 0x100)),          # APU_CONTROL_SW on
                (0x74B0, struct.pack("<H", 2 << 12)),        # STROBE_SW BRT
                (0x74C8, struct.pack("<H", (2 << 9) | 0x800)),  # MODE NVG, lights test
            ],
            counter=5,
        )
    )
    sw = hub.get_state()["generic"]["switches"]
    assert sw["fuel_dump"] == "ON"
    assert sw["apu"] == "ON"
    assert sw["ext_lights"] == "BRIGHT"
    assert sw["nvg_mode"] == "ON"
    assert sw["lamp_test"] is True
    await hub.stop()


def test_generic_switches_lights_live_fa18c() -> None:
    asyncio.run(_generic_live())


def test_fa18c_profile_extras_mapping() -> None:
    reg = ProfileRegistry(PROFILES)
    assert reg.resolve_command("fa18c", "LDG_TAXI", "ON") == ("LDG_TAXI_SW", "1")
    assert reg.resolve_command("fa18c", "LDG_TAXI", "OFF") == ("LDG_TAXI_SW", "0")
    assert reg.resolve_command("fa18c", "ECM_MODE", "XMIT") == ("ECM_MODE_SW", "4")
    assert reg.resolve_command("fa18c", "ECM_MODE", "OFF") == ("ECM_MODE_SW", "0")
    assert reg.resolve_command("fa18c", "ECM_MODE", None, live_values={"ECM_MODE_SW": 4}) == ("ECM_MODE_SW", "0")
    assert reg.resolve_command("fa18c", "ECM_MODE", None, live_values={"ECM_MODE_SW": 0}) == ("ECM_MODE_SW", "1")
    fcs = reg.resolve_command_full("fa18c", "FCS_RESET", None)
    assert fcs is not None and fcs.dcs_id == "FCS_RESET_BTN" and fcs.momentary


async def _extras_live() -> None:
    hub, sent = _live_hub(b"FA-18C_hornet\x00")
    hub.momentary_release_delay = 0.01
    # rotate output 2 = release at 0x7484 bits 11-12
    hub.udp._handle_datagram(_frame([(0x7484, struct.pack("<H", 2 << 11))], counter=2))
    assert hub.get_state()["fa18c"]["e_brake"] == "REL"
    # E-BRAKE is read-only: commands must not reach DCS.
    before = list(sent)
    await hub.handle_ws_command("fa18c", "E_BRAKE", "PARK")
    await hub.handle_ws_command("fa18c", "E_BRAKE", None)
    assert sent == before
    # pulled (bit 10) and rotated to park (1)
    hub.udp._handle_datagram(_frame([(0x7484, struct.pack("<H", (1 << 11) | (1 << 10)))], counter=3))
    hub._pending.clear()
    assert hub.get_state()["fa18c"]["e_brake"] == "PARK"

    await hub.handle_ws_command("fa18c", "LDG_TAXI", "ON")
    assert sent[-1] == ("LDG_TAXI_SW", "1")
    hub.udp._handle_datagram(_frame([(0x7480, struct.pack("<H", 0x8000))], counter=4))
    hub._pending.clear()
    assert hub.get_state()["fa18c"]["ldg_taxi"] == "ON"

    await hub.handle_ws_command("fa18c", "ECM_MODE", "REC")
    assert sent[-1] == ("ECM_MODE_SW", "3")
    hub.udp._handle_datagram(_frame([(0x7488, struct.pack("<H", 4 << 8))], counter=5))
    hub._pending.clear()
    assert hub.get_state()["fa18c"]["ecm_mode"] == "XMIT"

    sent.clear()
    await hub.handle_ws_command("fa18c", "FCS_RESET", None)
    await asyncio.sleep(0.03)
    assert sent == [("FCS_RESET_BTN", "1"), ("FCS_RESET_BTN", "0")]
    await hub.stop()


def test_fa18c_extras_live() -> None:
    asyncio.run(_extras_live())


def test_fa18c_extras_demo() -> None:
    sim = CockpitDemoSimulator()
    st = sim.handle_command("fa18c", "E_BRAKE", None)["fa18c"]
    assert st["e_brake"] == "PARK"
    st = sim.handle_command("fa18c", "E_BRAKE", None)["fa18c"]
    assert st["e_brake"] == "REL"
    st = sim.handle_command("fa18c", "LDG_TAXI", None)["fa18c"]
    assert st["ldg_taxi"] == "ON"
    st = sim.handle_command("fa18c", "ECM_MODE", None)["fa18c"]
    assert st["ecm_mode"] == "STBY"
    st = sim.handle_command("fa18c", "ECM_MODE", "XMIT")["fa18c"]
    assert st["ecm_mode"] == "XMIT"
    sim.handle_command("fa18c", "FCS_RESET", None)


def test_radio_maps_present() -> None:
    for ac in ("fa18c", "f16c", "a10c", "f14b", "ah64d", "f15e", "av8b", "m2000c", "ka50"):
        assert radio_map_for(ac) is not None
