"""Tests for FastAPI REST endpoints and WebSocket multi-client sync."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.config import Settings


def test_rest_endpoints_and_static_index() -> None:
    app = create_app(Settings(mode="demo"))
    with TestClient(app) as client:
        r_index = client.get("/")
        assert r_index.status_code == 200
        assert "CockpitPad Web" in r_index.text

        r_manifest = client.get("/manifest.json")
        assert r_manifest.status_code == 200
        assert r_manifest.json()["short_name"] == "CockpitPad"

        r_status = client.get("/api/status")
        assert r_status.status_code == 200
        body = r_status.json()
        assert body["mode"] == "demo"
        assert "fa18c" in body["profiles_loaded"]

        r_state = client.get("/api/state")
        assert r_state.status_code == 200
        assert "fa18c" in r_state.json()["state"]

        r_mode = client.post("/api/mode", json={"mode": "live"})
        assert r_mode.status_code == 200
        assert r_mode.json()["mode"] == "live"

        r_bad = client.post("/api/mode", json={"mode": "invalid"})
        assert r_bad.status_code == 400


def test_websocket_bidirectional_and_multiclient_sync() -> None:
    app = create_app(Settings(mode="demo"))
    with TestClient(app) as client:
        with client.websocket_connect("/ws") as ws1, client.websocket_connect("/ws") as ws2:
            snap1 = ws1.receive_json()
            snap2 = ws2.receive_json()
            assert snap1["type"] == "snapshot"
            assert snap2["type"] == "snapshot"

            # Client 1 presses F/A-18C UFC A/P -> both clients receive update
            ws1.send_json({"type": "command", "panel": "fa18c", "control": "UFC_AP"})
            upd1 = ws1.receive_json()
            upd2 = ws2.receive_json()
            assert upd1["type"] == "state_update"
            assert upd1["state"]["fa18c"]["mode"] == "A/P"
            assert upd2["state"]["fa18c"]["mode"] == "A/P"

            # Mode switch via WS propagates to both clients
            ws2.send_json({"type": "set_mode", "mode": "live"})
            m1 = ws1.receive_json()
            m2 = ws2.receive_json()
            assert m1["type"] == "mode_changed"
            assert m1["mode"] == "live"
            assert m2["mode"] == "live"
