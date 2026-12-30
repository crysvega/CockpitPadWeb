"""Tests for flight phase detection, waypoint navigation math, checklist signals, and API/WS flight actions."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.config import Settings
from backend.flight_telemetry import (
    DemoFlightSimulator,
    FlightTelemetryBridge,
    detect_flight_phase,
    evaluate_checklist_signals,
    format_eta,
    format_turn_instruction,
    haversine_km,
    initial_bearing_deg,
    relative_turn_deg,
)


def test_flight_phase_hysteresis() -> None:
    # Parked on ramp -> stays parked during slow taxi
    assert detect_flight_phase(alt_agl_m=0.5, ias_ms=0.0, gear_down=True, prev_phase="parked") == "parked"
    assert detect_flight_phase(alt_agl_m=1.0, ias_ms=10.0, gear_down=True, prev_phase="parked") == "parked"

    # Liftoff by AGL or airspeed -> flying
    assert detect_flight_phase(alt_agl_m=7.0, ias_ms=25.0, gear_down=True, prev_phase="parked") == "flying"
    assert detect_flight_phase(alt_agl_m=2.0, ias_ms=40.0, gear_down=True, prev_phase="parked") == "flying"

    # Hysteresis: stays flying briefly during flare/rollout until slow & on ground
    assert detect_flight_phase(alt_agl_m=2.0, ias_ms=20.0, gear_down=True, prev_phase="flying") == "flying"
    assert detect_flight_phase(alt_agl_m=1.0, ias_ms=8.0, gear_down=True, prev_phase="flying") == "parked"


def test_waypoint_navigation_math() -> None:
    # 1 degree latitude is ~111.2 km due North
    dist = haversine_km(41.0, 41.0, 42.0, 41.0)
    assert 110.5 <= dist <= 112.0
    brg = initial_bearing_deg(41.0, 41.0, 42.0, 41.0)
    assert brg < 0.5 or brg > 359.5

    # Turn direction across 0/360 wrap-around
    assert relative_turn_deg(350.0, 10.0) == 20.0
    assert relative_turn_deg(10.0, 350.0) == -20.0

    turn_left = format_turn_instruction(328.0, 313.0, 8.5)
    assert turn_left["direction"] == "left"
    assert turn_left["degrees"] == 15
    assert turn_left["text"] == "Left 15°"

    turn_right = format_turn_instruction(10.0, 31.0, 17.0)
    assert turn_right["direction"] == "right"
    assert turn_right["degrees"] == 21
    assert turn_right["text"] == "Right 21°"

    assert format_turn_instruction(0.0, 90.0, 0.1)["direction"] == "here"
    assert format_eta(8.5, 330.0) == "under 1 min"
    assert format_eta(40.0, 200.0) == "6 min"
    assert format_eta(10.0, 0.0) == ""


def test_checklist_auto_completion_signals() -> None:
    telemetry = {
        "rpm_left": 71.0,
        "rpm_right": 0.0,
        "gear": 1.0,
        "flaps": 0.5,
        "canopy": 0.0,
        "ias_ms": 0.0,
    }
    cockpit_state = {
        "fa18c": {"e_brake": "REL"},
        "generic": {
            "switches": {
                "apu": "ON",
                "master_arm": "ARM",
                "ext_lights": "BRIGHT",
                "landing_gear": "DOWN",
            }
        },
    }
    sig = evaluate_checklist_signals(telemetry, cockpit_state=cockpit_state, phase="parked")
    assert sig["battery_on"] is True
    assert sig["apu_on"] is True
    assert sig["canopy_closed"] is True
    assert sig["left_engine_started"] is True
    assert sig["right_engine_started"] is False
    assert sig["flaps_set"] is True
    assert sig["parking_brake_off"] is True
    assert sig["gear_down"] is True
    assert sig["gear_up"] is False
    assert sig["master_arm_on"] is True
    assert sig["ext_lights_on"] is True
    assert sig["airborne"] is False


def test_flight_bridge_packet_ingestion_and_waypoints() -> None:
    bridge = FlightTelemetryBridge()
    pkt1 = {
        "aircraft": "FA-18C_hornet",
        "ias_ms": 0.0,
        "alt_agl_m": 0.2,
        "hdg_deg": 12.0,
        "lat": 41.6103,
        "lon": 41.5997,
        "rpm_left": 65.0,
        "rpm_right": 65.0,
        "gear": 1.0,
        "flaps": 0.5,
        "canopy": 0.0,
        "waypoints": [
            {"index": 0, "name": "Batumi", "lat": 41.6103, "lon": 41.5997, "alt_m": 10},
            {"index": 1, "name": "WP 1", "lat": 41.7620, "lon": 41.6780, "alt_m": 1200},
            {"index": 2, "name": "WP 2", "lat": 41.8850, "lon": 41.5120, "alt_m": 1500},
        ],
    }
    bridge.handle_packet(json.dumps(pkt1).encode("utf-8"))
    assert bridge.receiving is True
    assert bridge.phase == "parked"
    assert len(bridge.waypoints) == 3
    assert bridge.active_waypoint_index == 1

    # Second packet airborne with waypoints: null should preserve cached route & switch to flying
    pkt2 = dict(pkt1, ias_ms=165.0, alt_agl_m=1200.0, gear=0.0, waypoints=None)
    bridge.handle_packet(json.dumps(pkt2).encode("utf-8"))
    assert bridge.phase == "flying"
    assert len(bridge.waypoints) == 3
    assert bridge.cycle_waypoint(1) == 2
    assert bridge.set_waypoint(1) == 1


def test_demo_flight_simulator_and_api_ws() -> None:
    sim = DemoFlightSimulator()
    assert sim.phase == "parked"
    sim.set_phase("flying")
    assert sim.phase == "flying"
    lat0, lon0 = sim.lat, sim.lon
    sim.step(dt=1.0)
    assert (sim.lat, sim.lon) != (lat0, lon0)

    app = create_app(Settings(mode="demo", flight_export_port=0))
    with TestClient(app) as client:
        st = client.get("/api/status").json()
        assert st["version"] == "0.4.5"
        assert "flight_export" in st

        r_fly = client.post("/api/flight/demo-phase", json={"phase": "flying"})
        assert r_fly.status_code == 200
        assert r_fly.json()["phase"] == "flying"
        assert r_fly.json()["active_waypoint"]["index"] == 2

        r_wp = client.post("/api/flight/waypoint", json={"index": 3})
        assert r_wp.status_code == 200
        assert r_wp.json()["active_waypoint"]["index"] == 3
        assert r_wp.json()["active_waypoint"]["is_home"] is False

        # Tapping Way Home selects Home (index 0) as active RTB destination
        r_home = client.post("/api/flight/waypoint", json={"index": 0})
        assert r_home.status_code == 200
        assert r_home.json()["active_waypoint"]["index"] == 0
        assert r_home.json()["active_waypoint"]["is_home"] is True

        r_park = client.post("/api/flight/demo-phase", json={"phase": "parked"})
        assert r_park.status_code == 200
        assert r_park.json()["phase"] == "parked"

        with client.websocket_connect("/ws") as ws:
            snap = ws.receive_json()
            assert snap["state"]["flight"]["phase"] == "parked"
            ws.send_json({"type": "flight_action", "action": "set_demo_phase", "phase": "flying"})
            upd = ws.receive_json()
            assert upd["state"]["flight"]["phase"] == "flying"


def test_vr_kneeboard_route_and_assets() -> None:
    app = create_app(Settings(mode="demo", flight_export_port=0))
    with TestClient(app) as client:
        r_vr = client.get("/?vr=1")
        assert r_vr.status_code == 200
        assert "vr-kneeboard-root" in r_vr.text
        assert "?v=0.4.3" in r_vr.text

        r_js = client.get("/js/panels/vr_kneeboard.js")
        assert r_js.status_code == 200
        assert "createVRKneeboard" in r_js.text
        # v0.4.2: native OpenKneeboard Web Dashboard / Page-Based Content integration
        for token in (
            "window.OpenKneeboard",
            "SetPreferredPixelSize",
            "EnableExperimentalFeatures",
            "PageBasedContent",
            "2024073001",
            "GetPages",
            "SetPages",
            "pageChanged",
            "RequestPageChange",
        ):
            assert token in r_js.text, token

        r_st = client.get("/api/status")
        assert r_st.status_code == 200
        assert r_st.json()["version"] == "0.4.5"


def test_default_mode_is_live() -> None:
    assert Settings().mode == "live"
    app = create_app(Settings(flight_export_port=0, multicast_port=0))
    assert app.state.hub.mode == "live"


def test_auto_live_switch_on_flight_export_packet_in_demo_mode() -> None:
    """A real CockpitPadExport.lua packet received while in demo mode switches to live."""
    app = create_app(Settings(mode="demo", flight_export_port=0, multicast_port=0))
    hub = app.state.hub
    with TestClient(app) as client:
        st = client.get("/api/status").json()
        assert st["mode"] == "demo"
        assert st["dcs_live"] is False

        with client.websocket_connect("/ws") as ws:
            snap = ws.receive_json()
            assert snap["mode"] == "demo"

            pkt = {
                "aircraft": "FA-18C_hornet",
                "ias_ms": 0.0,
                "alt_agl_m": 0.2,
                "hdg_deg": 12.0,
                "lat": 41.6103,
                "lon": 41.5997,
                "rpm_left": 0.0,
                "rpm_right": 0.0,
            }
            hub.flight_bridge.handle_packet(json.dumps(pkt).encode("utf-8"))

            msg = ws.receive_json()
            assert msg["type"] == "mode_changed"
            assert msg["mode"] == "live"
            assert msg["auto_live"] is True
            assert msg["status"]["mode"] == "live"
            assert msg["status"]["dcs_live"] is True
            assert msg["state"]["flight"]["source"] == "live_export"
            assert msg["state"]["flight"]["connected"] is True

        st = client.get("/api/status").json()
        assert st["mode"] == "live"
        assert st["dcs_connected"] is True
        assert hub.mode == "live"


def test_demo_mode_stays_demo_without_live_packets() -> None:
    app = create_app(Settings(mode="demo", flight_export_port=0, multicast_port=0))
    with TestClient(app) as client:
        client.post("/api/flight/demo-phase", json={"phase": "flying"})
        st = client.get("/api/status").json()
        assert st["mode"] == "demo"
        assert st["dcs_live"] is False
        state = client.get("/api/state").json()["state"]
        assert state["flight"]["source"] == "demo"
        assert state["flight"]["connected"] is False
