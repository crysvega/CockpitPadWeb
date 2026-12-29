"""Comprehensive tests for all 10 DCS aircraft panels + Generic selector option."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.config import Settings
from backend.dcs_bios import AIRCRAFT_CATALOG, ProfileRegistry, resolve_dcs_aircraft_id
from backend.demo_sim import CockpitDemoSimulator

ALL_10_AIRCRAFT = [
    "fa18c",
    "f16c",
    "a10c",
    "f14b",
    "ah64d",
    "f15e",
    "av8b",
    "m2000c",
    "ka50",
    "fc3",
]

ALL_11_SELECTOR_IDS = ALL_10_AIRCRAFT + ["generic"]


def test_aircraft_catalog_and_profiles_loaded() -> None:
    ids = [entry["id"] for entry in AIRCRAFT_CATALOG]
    assert ids == ALL_11_SELECTOR_IDS
    assert len(AIRCRAFT_CATALOG) == 11

    profiles_dir = Path(__file__).resolve().parent.parent / "profiles"
    registry = ProfileRegistry(profiles_dir)
    for panel_id in ALL_11_SELECTOR_IDS + ["radios"]:
        assert panel_id in registry.profiles, f"Missing profile: {panel_id}"
        assert len(registry.profiles[panel_id].inputs) > 0


@pytest.mark.parametrize(
    "raw_name,expected_id",
    [
        ("FA-18C_hornet", "fa18c"),
        ("F-16C_50", "f16c"),
        ("A-10C_2", "a10c"),
        ("A-10C", "a10c"),
        ("F-14B", "f14b"),
        ("F-14A-135-GR", "f14b"),
        ("AH-64D_BLK_II", "ah64d"),
        ("F-15ESE", "f15e"),
        ("AV8BNA", "av8b"),
        ("M-2000C", "m2000c"),
        ("Ka-50_3", "ka50"),
        ("Ka-50", "ka50"),
        ("Su-25T", "fc3"),
        ("Su-33", "fc3"),
        ("F-15C", "fc3"),
        ("MiG-29A", "fc3"),
        ("UH-1H", "generic"),
        ("F-4E-45MC", "generic"),
        ("Mi-24P", "generic"),
        ("", None),
        ("   ", None),
        (None, None),
    ],
)
def test_dcs_bios_aircraft_autodetect(raw_name: str | None, expected_id: str | None) -> None:
    assert resolve_dcs_aircraft_id(raw_name) == expected_id


def test_demo_sim_fa18c_and_f16c_combat_strips() -> None:
    sim = CockpitDemoSimulator()
    # F/A-18C combat strip
    st = sim.handle_command("fa18c", "MASTER_ARM")["fa18c"]
    assert st["master_arm"] == "ARM"
    st = sim.handle_command("fa18c", "MASTER_MODE_AA")["fa18c"]
    assert st["master_mode"] == "A/A"
    st = sim.handle_command("fa18c", "HOOK")["fa18c"]
    assert st["hook"] == "DOWN"
    st = sim.handle_command("fa18c", "FLAPS")["fa18c"]
    assert st["flaps"] == "HALF"

    # F-16C combat strip
    st16 = sim.handle_command("f16c", "MASTER_ARM")["f16c"]
    assert st16["master_arm"] == "SIM"
    st16 = sim.handle_command("f16c", "CAT_LIMITER")["f16c"]
    assert st16["cat_limiter"] == "CAT III"
    before_ch = st16["cmds"]["chaff"]
    st16 = sim.handle_command("f16c", "CMDS_DISPENSE")["f16c"]
    assert st16["cmds"]["chaff"] == before_ch - 2


def test_demo_sim_all_8_new_aircraft_and_generic() -> None:
    sim = CockpitDemoSimulator()

    # 1. A-10C II
    s = sim.handle_command("a10c", "UFC_STEER_UP")["a10c"]
    assert s["steerpoint"] == 2
    s = sim.handle_command("a10c", "AHCP_MASTER_ARM")["a10c"]
    assert s["ahcp"]["master_arm"] == "TRAIN"
    s = sim.handle_command("a10c", "CMSP_DISPENSE")["a10c"]
    assert s["cmsp"]["chaff"] == 238

    # 2. F-14B Tomcat
    s = sim.handle_command("f14b", "MASTER_ARM")["f14b"]
    assert s["master_arm"] == "ARM"
    s = sim.handle_command("f14b", "WING_SWEEP_INC")["f14b"]
    assert s["wing_sweep_mode"] == "MAN" and s["wing_sweep_angle"] == 28
    s = sim.handle_command("f14b", "TACAN_BAND")["f14b"]
    assert s["tacan_band"] == "Y"

    # 3. AH-64D Apache
    sim.handle_command("ah64d", "KU_CLR")
    for ch in "W02":
        sim.handle_command("ah64d", f"KU_{ch}")
    s = sim.handle_command("ah64d", "KU_ENTER")["ah64d"]
    assert s["ku_last_entry"] == "W02"
    s = sim.handle_command("ah64d", "WAS_MSL")["ah64d"]
    assert s["was"] == "MSL"
    s = sim.handle_command("ah64d", "FLARE_DISP")["ah64d"]
    assert s["flare"] == 59

    # 4. F-15E Strike Eagle
    s = sim.handle_command("f15e", "MODE_AG")["f15e"]
    assert s["master_mode"] == "A/G"
    s = sim.handle_command("f15e", "UFC_PB2")["f15e"]
    assert s["menu"] == "TCN"
    s = sim.handle_command("f15e", "AIRBRAKE")["f15e"]
    assert s["airbrake"] == "OUT"

    # 5. AV-8B Harrier
    s = sim.handle_command("av8b", "NOZZLE_SET", 82)["av8b"]
    assert s["nozzle"] == 82
    s = sim.handle_command("av8b", "H2O_MODE")["av8b"]
    assert s["h2o_mode"] == "TO" and s["h2o_lbs"] == 490
    s = sim.handle_command("av8b", "ODU_2")["av8b"]
    assert s["odu_cues"][1] == ":"

    # 6. Mirage 2000C
    s = sim.handle_command("m2000c", "PCN_MODE", "ALT")["m2000c"]
    assert s["pcn"]["mode"] == "ALT"
    s = sim.handle_command("m2000c", "PCA_WPN", "530")["m2000c"]
    assert s["pca"]["weapon"] == "530"
    s = sim.handle_command("m2000c", "AP_MASTER")["m2000c"]
    assert s["ap"]["master"] is True

    # 7. Ka-50 Black Shark III
    s = sim.handle_command("ka50", "PVI_WIND")["ka50"]
    assert s["pvi"]["mode"] == "WIND"
    s = sim.handle_command("ka50", "LASER")["ka50"]
    assert s["weapons"]["laser"] == "ON"
    s = sim.handle_command("ka50", "AP_HOVER")["ka50"]
    assert s["ap"]["hover"] is True

    # 8. FC3 / Su-25T / Su-33
    s = sim.handle_command("fc3", "MODE_BVR")["fc3"]
    assert s["master_mode"] == "BVR"
    s = sim.handle_command("fc3", "NEXT_WPN")["fc3"]
    assert s["weapon"] == "R-27ER"
    s = sim.handle_command("fc3", "AP_ALT")["fc3"]
    assert s["ap_mode"] == "ALT"

    # 9. Generic
    s = sim.handle_command("generic", "APU")["generic"]
    assert s["switches"]["apu"] == "ON"


def test_api_status_catalog_and_ws_multi_aircraft() -> None:
    app = create_app(Settings(multicast_port=0))
    with TestClient(app) as client:
        res = client.get("/api/status")
        assert res.status_code == 200
        body = res.json()
        assert len(body["aircraft_catalog"]) == 11
        assert [c["id"] for c in body["aircraft_catalog"]] == ALL_11_SELECTOR_IDS
        for p in ALL_11_SELECTOR_IDS + ["radios"]:
            assert p in body["profiles_loaded"]
        assert body["detected_aircraft"] == ""
        assert body["detected_aircraft_id"] is None

        # Simulate live DCS-BIOS aircraft detection (recognized + fallback to generic)
        hub = app.state.hub
        hub.udp.active_aircraft = "AH-64D_BLK_II"
        st = client.get("/api/status").json()
        assert st["detected_aircraft"] == "AH-64D_BLK_II"
        assert st["detected_aircraft_id"] == "ah64d"

        hub.udp.active_aircraft = "F-4E-45MC"
        st2 = client.get("/api/status").json()
        assert st2["detected_aircraft"] == "F-4E-45MC"
        assert st2["detected_aircraft_id"] == "generic"

        # Verify WebSocket commands across multiple aircraft panels
        with client.websocket_connect("/ws") as ws:
            snap = ws.receive_json()
            assert snap["type"] == "snapshot"
            for ac_id in ALL_11_SELECTOR_IDS:
                assert ac_id in snap["state"]

            ws.send_json({"type": "command", "panel": "av8b", "control": "NOZZLE_SET", "value": 60})
            upd = ws.receive_json()
            assert upd["state"]["av8b"]["nozzle"] == 60

            ws.send_json({"type": "command", "panel": "ka50", "control": "AP_ALT"})
            upd2 = ws.receive_json()
            assert upd2["state"]["ka50"]["ap"]["alt"] is True
