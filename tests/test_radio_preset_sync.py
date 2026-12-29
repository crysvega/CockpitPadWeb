"""Live preset auto-learning, Sync Presets, and saved server preset profiles."""

from __future__ import annotations

import asyncio
import struct

from backend.app import CockpitPadHub
from backend.config import Settings
from backend.radio_presets import normalize_mhz


def _frame(chunks, counter=1):
    parts = [b"\x55\x55\x55\x55"]
    for addr, payload in chunks:
        if len(payload) % 2 == 1:
            payload += b"\x00"
        parts.append(struct.pack("<HH", addr, len(payload)))
        parts.append(payload)
    parts.append(struct.pack("<HHH", 0xFFFE, 2, counter))
    return b"".join(parts)


def _hub(tmp_path, mode="live", aircraft=b"FA-18C_hornet\x00"):
    hub = CockpitPadHub(Settings(mode=mode, multicast_port=0, project_root=tmp_path))
    sent = []
    hub.udp.send_command = lambda c, v: sent.append((c, str(v))) or b""  # type: ignore[method-assign]
    if aircraft:
        hub.udp._handle_datagram(_frame([(0x0000, aircraft)]))
    hub.sync_step_delay = 0.0
    hub.sync_poll_s = 0.01
    hub.ufc_press_s = 0.0
    return hub, sent


def test_normalize_mhz():
    assert normalize_mhz("251.000") == "251.000"
    assert normalize_mhz("251000") == "251.000"
    assert normalize_mhz(" 251.000") == "251.000"
    assert normalize_mhz("127.500") == "127.500"
    assert normalize_mhz("M") is None


def test_passive_learning_from_direct_frequency(tmp_path):
    hub, _ = _hub(tmp_path)
    hub.udp._handle_datagram(
        _frame([(0x7404, struct.pack("<H", 4)), (0x7592, b"299.975")], counter=2)
    )
    preset = hub.get_state()["radios"]["comm1"]["presets"][3]
    assert preset["ch"] == 4
    assert preset["freq"] == "299.975"
    assert preset["learned"] is True
    assert preset["label"] == "CH 4 — 299.975"


def test_passive_learning_fa18c_scratchpad_after_pull(tmp_path):
    hub, _ = _hub(tmp_path)
    # No direct frequency string; channel 6, COMM1 pull active, scratchpad shows 305000.
    hub.live_values["COMM1_CHANNEL_NUMERIC"] = 6
    hub.live_values["UFC_COMM1_PULL"] = 1
    hub.live_values["UFC_SCRATCHPAD_NUMBER_DISPLAY"] = " 305000"
    hub.live_values.pop("COMM1", None)
    hub._learn_live_presets()
    preset = hub.demo.comm1_presets[5]
    assert preset["freq"] == "305.000"
    assert preset["learned"] is True


def _simulate_fa18c(hub, sent, start=3):
    channels = {"comm1": start, "comm2": start}
    freqs = {ch: f"{250 + ch:03d}.{(ch * 25) % 1000:03d}" for ch in range(1, 21)}

    def send(c, v):
        sent.append((c, str(v)))
        unit = "comm2" if "COMM2" in c else "comm1"
        if c.endswith("CHANNEL_SELECT"):
            channels[unit] += 1 if v == "INC" else -1
            key = "COMM1_CHANNEL_NUMERIC" if unit == "comm1" else "COMM2_CHANNEL_NUMERIC"
            hub.live_values[key] = channels[unit]
        if c.endswith("_PULL") and str(v) == "1":
            ch = channels[unit]
            hub.live_values["UFC_SCRATCHPAD_NUMBER_DISPLAY"] = freqs.get(ch, "")
        return b""

    hub.udp.send_command = send  # type: ignore[method-assign]
    hub.live_values["COMM1_CHANNEL_NUMERIC"] = start
    hub.live_values["COMM2_CHANNEL_NUMERIC"] = start
    return channels, freqs


def test_live_sync_scans_and_restores_channel(tmp_path):
    async def run():
        hub, sent = _hub(tmp_path)
        channels, freqs = _simulate_fa18c(hub, sent, start=3)
        hub.start_preset_sync("comm1")
        await hub._sync_task
        presets = hub.demo.comm1_presets
        assert [p["freq"] for p in presets] == [freqs[ch] for ch in range(1, 21)]
        assert all(p["learned"] for p in presets)
        assert channels["comm1"] == 3
        assert ("UFC_COMM1_PULL", "1") in sent
        assert ("UFC_COMM1_PULL", "0") in sent
        assert hub.sync_status["running"] is False
        assert hub.sync_status["message"] == "PRESETS SYNCED"
        await hub.stop()

    asyncio.run(run())


def test_live_sync_cancel_restores_channel(tmp_path):
    async def run():
        hub, sent = _hub(tmp_path)
        channels, _ = _simulate_fa18c(hub, sent, start=8)
        hub.sync_step_delay = 0.01
        hub.start_preset_sync("comm1")
        await asyncio.sleep(0.05)
        hub.stop_preset_sync()
        await hub._sync_task
        assert channels["comm1"] == 8
        assert hub.sync_status["message"] == "SYNC STOPPED"
        learned = sum(1 for p in hub.demo.comm1_presets if p["learned"])
        assert learned < 20
        await hub.stop()

    asyncio.run(run())


def test_demo_sync_marks_presets(tmp_path):
    async def run():
        hub, _ = _hub(tmp_path, mode="demo", aircraft=None)
        hub.start_preset_sync("both")
        await hub._sync_task
        state = hub.get_state()["radios"]
        assert all(p["learned"] for p in state["comm1"]["presets"])
        assert all(p["learned"] for p in state["comm2"]["presets"])
        assert state["preset_sync"]["message"] == "PRESETS SYNCED"
        await hub.stop()

    asyncio.run(run())


def test_server_preset_profiles_save_load_delete_reset(tmp_path):
    hub, _ = _hub(tmp_path, mode="demo", aircraft=None)
    hub.demo.comm1_presets[0]["freq"] = "299.975"
    hub.demo.comm1_presets[0]["learned"] = True
    name = hub.save_preset_profile("Contention")
    assert name == "Contention"
    assert hub.preset_store.names() == ["Contention"]
    assert (tmp_path / "data" / "radio_presets.json").exists()

    hub.reset_preset_tables()
    assert hub.demo.comm1_presets[0]["freq"] == "251.000"
    assert hub.active_preset_profile is None

    assert hub.load_preset_profile("Contention") is True
    assert hub.demo.comm1_presets[0]["freq"] == "299.975"
    assert hub.get_state()["radios"]["active_preset_profile"] == "Contention"
    assert hub.load_preset_profile("missing") is False

    assert hub.delete_preset_profile("Contention") is True
    assert hub.preset_store.names() == []
    assert hub.delete_preset_profile("Contention") is False


def test_radio_preset_rest_api(tmp_path):
    from fastapi.testclient import TestClient
    from backend.app import create_app

    app = create_app(Settings(mode="demo", multicast_port=0, project_root=tmp_path))
    with TestClient(app) as client:
        hub = app.state.hub
        hub.demo.comm2_presets[1]["freq"] = "123.456"
        r = client.post("/api/radio-presets", json={"name": "Training"})
        assert r.status_code == 200
        assert client.get("/api/radio-presets").json()["profiles"] == ["Training"]
        hub.reset_preset_tables()
        assert client.post("/api/radio-presets/load", json={"name": "Training"}).status_code == 200
        assert hub.demo.comm2_presets[1]["freq"] == "123.456"
        assert client.delete("/api/radio-presets/Training").status_code == 200
        assert client.get("/api/radio-presets").json()["profiles"] == []
        assert client.post("/api/radio-presets/reset").status_code == 200
