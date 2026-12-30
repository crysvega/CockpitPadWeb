"""FastAPI + WebSocket server for CockpitPad Web."""

from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import Settings, detect_dcs_bios_installation, get_lan_ipv4_addresses
from .dcs_bios import AIRCRAFT_CATALOG, DCSBiosParser, DCSBiosUDPBridge, ProfileRegistry, resolve_dcs_aircraft_id
from .demo_sim import CockpitDemoSimulator, UHF_PRESETS, VHF_PRESETS, _freq_key
from .flight_telemetry import DemoFlightSimulator, FlightTelemetryBridge, build_flight_snapshot
from .radio_presets import PresetProfileStore, default_presets, learned_label, normalize_mhz
from .radio_controls import (
    clean_frequency,
    frequency_to_ufc_digits,
    normalize_set_frequency,
    parse_channel,
    pct_to_pot,
    pot_to_pct,
    radio_map_for,
)

logger = logging.getLogger("cockpitpad.app")


class ModeRequest(BaseModel):
    mode: str


class DemoPhaseRequest(BaseModel):
    phase: str


class WaypointRequest(BaseModel):
    index: int | None = None
    delta: int | None = None



def match_preset_by_frequency(freq: Any, presets: list[dict[str, str]]) -> tuple[int, str] | None:
    key = _freq_key(freq)
    if key is None:
        return None
    for p in presets:
        if _freq_key(p["freq"]) == key:
            return int(p["ch"]), p["label"]
    return None


class CockpitPadHub:
    """Coordinates WebSocket clients, Demo Simulator, and Live DCS-BIOS bridge."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.mode: str = settings.mode if settings.mode in ("demo", "live") else "demo"
        self.clients: set[WebSocket] = set()
        self.demo = CockpitDemoSimulator()
        self.profiles = ProfileRegistry(settings.profiles_dir)
        self.live_values: dict[str, Any] = {}
        self.dcs_bios_install = detect_dcs_bios_installation()
        self.momentary_release_delay: float = 0.065

        self._loop: asyncio.AbstractEventLoop | None = None
        self._active_output_panel: str | None = None
        self._momentary_release_tasks: dict[str, asyncio.Task[None]] = {}
        # Optimistic live values held briefly until DCS-BIOS echoes the commanded state.
        self._pending: dict[str, tuple[Any, float]] = {}
        self.pending_hold_s: float = 1.5
        self._radio_step_tasks: dict[str, asyncio.Task[None]] = {}
        self.radio_step_delay: float = 0.07
        self._canopy_release_task: asyncio.Task[None] | None = None
        self.canopy_close_hold_s: float = 8.0
        self._radio_tune_tasks: dict[str, asyncio.Task[None]] = {}
        self.ufc_press_s: float = 0.07
        self.ufc_gap_s: float = 0.08
        self.preset_store = PresetProfileStore(settings.project_root / "data" / "radio_presets.json")
        self._preset_defaults = {
            "comm1": default_presets(UHF_PRESETS),
            "comm2": default_presets(VHF_PRESETS),
        }
        self._sync_task: asyncio.Task[None] | None = None
        self._sync_cancel = False
        self.sync_status: dict[str, Any] = {
            "running": False,
            "unit": None,
            "channel": 0,
            "total": 20,
            "message": "",
        }
        self.active_preset_profile: str | None = None
        self.sync_step_delay: float = 0.12
        self.sync_poll_s: float = 0.35
        self._pull_seen_at: dict[str, float] = {}
        self.ufc_channel_settle_s: float = 0.25
        # Start with only MetadataStart (_ACFT_NAME) registered; scope aircraft outputs dynamically
        # on _ACFT_NAME detection to avoid cross-aircraft DCS-BIOS address collisions.
        self.parser = DCSBiosParser()
        self.udp = DCSBiosUDPBridge(
            parser=self.parser,
            multicast_group=settings.multicast_group,
            multicast_port=settings.multicast_port,
            cmd_host=settings.dcs_cmd_host,
            cmd_port=settings.dcs_cmd_port,
            on_changes=self._on_dcs_changes,
        )
        self.demo_flight = DemoFlightSimulator()
        self.flight_bridge = FlightTelemetryBridge(
            host=settings.flight_export_host,
            port=settings.flight_export_port,
            on_update=self._on_flight_export,
        )
        self._flight_tick_task: asyncio.Task[None] | None = None
        self._last_flight_broadcast: float = 0.0

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        await self.udp.start()
        await self.flight_bridge.start()
        self._flight_tick_task = asyncio.create_task(self._flight_tick_loop())

    async def stop(self) -> None:
        for task in list(self._momentary_release_tasks.values()):
            task.cancel()
        self._momentary_release_tasks.clear()
        for task in list(self._radio_step_tasks.values()):
            task.cancel()
        self._radio_step_tasks.clear()
        for task in list(self._radio_tune_tasks.values()):
            task.cancel()
        self._radio_tune_tasks.clear()
        if self._sync_task is not None:
            self._sync_task.cancel()
        if self._canopy_release_task is not None:
            self._canopy_release_task.cancel()
        if self._flight_tick_task is not None:
            self._flight_tick_task.cancel()
            self._flight_tick_task = None
        await self.flight_bridge.stop()
        await self.udp.stop()

    def _maybe_auto_live(self, source: str) -> None:
        """Auto-Live: a real DCS packet received while in demo mode switches the server to live.

        Only called from the UDP receive callbacks, so demo-only servers (and tests that never
        receive a packet) stay in demo mode.
        """
        if self.mode != "demo" or not self._loop:
            return
        self.mode = "live"
        logger.info("Auto-Live: switched demo -> live after receiving DCS telemetry (%s)", source)
        self._loop.create_task(
            self.broadcast(
                {
                    "type": "mode_changed",
                    "mode": self.mode,
                    "auto_live": True,
                    "auto_live_source": source,
                    "status": self.status(),
                    "state": self.get_state(),
                }
            )
        )

    def dcs_live(self) -> bool:
        """True while real DCS telemetry (CockpitPadExport.lua or DCS-BIOS) is actively flowing."""
        return bool(self.flight_bridge.receiving or self.udp.is_receiving_live_data)

    def _on_flight_export(self, _pkt: dict[str, Any]) -> None:
        self._maybe_auto_live("flight_export")
        if self.mode != "live" or not self._loop or not self.clients:
            return
        now = time.monotonic()
        if (now - self._last_flight_broadcast) < 0.25:
            return
        self._last_flight_broadcast = now
        self._loop.create_task(self._broadcast_state())

    async def _flight_tick_loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(0.35)
                # Auto-Live fallback: DCS-BIOS datagrams that decode to no changes do not reach
                # _on_dcs_changes, but they still mark the bridge as receiving.
                if self.mode == "demo":
                    if self.flight_bridge.receiving:
                        self._maybe_auto_live("flight_export")
                    elif self.udp.is_receiving_live_data:
                        self._maybe_auto_live("dcs_bios")
                if self.mode == "demo" and self.demo_flight.phase == "flying":
                    self.demo_flight.step()
                    if self.clients:
                        await self._broadcast_state()
        except asyncio.CancelledError:
            pass

    async def handle_flight_action(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        if action == "set_demo_phase":
            self.demo_flight.set_phase(str(payload.get("phase", "parked")))
        elif action == "set_waypoint":
            idx = int(payload.get("index", 1))
            if self.mode == "live" and self.flight_bridge.receiving:
                self.flight_bridge.set_waypoint(idx)
            else:
                self.demo_flight.set_waypoint(idx)
        elif action == "cycle_waypoint":
            delta = int(payload.get("delta", 1))
            if self.mode == "live" and self.flight_bridge.receiving:
                self.flight_bridge.cycle_waypoint(delta)
            else:
                self.demo_flight.cycle_waypoint(delta)
        state = self.get_state()
        await self._broadcast_state()
        return state["flight"]

    def _sync_parser_for_aircraft(self, detected_raw: str) -> dict[str, Any]:
        """Scope parser output controls strictly to the detected DCS aircraft."""
        panel_id = resolve_dcs_aircraft_id(detected_raw)
        if panel_id == self._active_output_panel:
            return {}
        self._active_output_panel = panel_id
        controls = list(self.profiles.outputs_for_panel(panel_id)) if panel_id else []
        # Register the active aircraft's radio outputs (volume knobs, frequencies, channels)
        # alongside its cockpit outputs so the shared Radios panel gets live readback.
        known = {c.identifier for c in controls}
        rmap = radio_map_for(panel_id)
        if rmap is not None:
            controls.extend(o for o in rmap.outputs() if o.identifier not in known)
        self.parser.set_controls(controls)
        acft_name = self.live_values.get("_ACFT_NAME", detected_raw)
        self.live_values.clear()
        if acft_name:
            self.live_values["_ACFT_NAME"] = acft_name
        decoded = self.parser.decode_all()
        self.live_values.update(decoded)
        return decoded

    def _on_dcs_changes(self, changes: dict[str, Any]) -> None:
        self._maybe_auto_live("dcs_bios")
        self.live_values.update(changes)
        detected_raw = self.udp.active_aircraft
        if "_ACFT_NAME" in changes or (detected_raw and resolve_dcs_aircraft_id(detected_raw) != self._active_output_panel):
            extra = self._sync_parser_for_aircraft(detected_raw)
            if extra:
                changes = {**changes, **extra}
        if self.mode == "live":
            self._learn_live_presets()
        if self.mode == "live" and self._loop and self.clients:
            payload = {
                "type": "state_update",
                "mode": self.mode,
                "live_changes": changes,
                "detected_aircraft": detected_raw,
                "detected_aircraft_id": resolve_dcs_aircraft_id(detected_raw),
                "status": self.status(),
                "state": self.get_state(),
            }
            self._loop.create_task(self.broadcast(payload))

    def get_state(self) -> dict[str, Any]:
        """Return full panel state snapshot (demo state overlaid with live telemetry in live mode)."""
        state = self.demo.snapshot()
        if self.mode == "live" and self.live_values:
            self._overlay_live_values(state)
        radios = state.get("radios", {})
        if "comm1" in radios:
            radios["comm1"]["presets"] = [dict(p) for p in self.demo.comm1_presets]
        if "comm2" in radios:
            radios["comm2"]["presets"] = [dict(p) for p in self.demo.comm2_presets]
        radios["preset_sync"] = dict(self.sync_status)
        radios["preset_profiles"] = self.preset_store.names()
        radios["active_preset_profile"] = self.active_preset_profile
        state["flight"] = build_flight_snapshot(
            mode=self.mode,
            bridge=self.flight_bridge,
            demo_flight=self.demo_flight,
            cockpit_state=state,
            live_values=self.live_values if self.mode == "live" else None,
        )
        return state

    def _overlay_live_values(self, state: dict[str, Any]) -> None:
        lv = self.live_values
        active_panel = self._active_output_panel or resolve_dcs_aircraft_id(self.udp.active_aircraft)
        gen = state["generic"]

        # Overlay F/A-18C UFC displays, switches & alerts
        fa = state["fa18c"]
        if "UFC_SCRATCHPAD_STRING_1_DISPLAY" in lv:
            fa["scratchpad_str1"] = lv["UFC_SCRATCHPAD_STRING_1_DISPLAY"]
        if "UFC_SCRATCHPAD_STRING_2_DISPLAY" in lv:
            fa["scratchpad_str2"] = lv["UFC_SCRATCHPAD_STRING_2_DISPLAY"]
        if "UFC_SCRATCHPAD_NUMBER_DISPLAY" in lv:
            sp_num = str(lv["UFC_SCRATCHPAD_NUMBER_DISPLAY"])
            fa["scratchpad_num"] = sp_num
            fa["powered"] = sp_num.strip().upper() != "OFF"
        for i in range(5):
            ok = f"UFC_OPTION_DISPLAY_{i + 1}"
            ck = f"UFC_OPTION_CUEING_{i + 1}"
            if ok in lv:
                fa["options"][i] = lv[ok]
            if ck in lv:
                fa["cues"][i] = lv[ck]
        if "UFC_COMM1_DISPLAY" in lv:
            fa["comm1"] = lv["UFC_COMM1_DISPLAY"]
        if "UFC_COMM2_DISPLAY" in lv:
            fa["comm2"] = lv["UFC_COMM2_DISPLAY"]

        if active_panel in (None, "fa18c"):
            if "FLAP_SW" in lv:
                flap_map = {0: "FULL", 1: "HALF", 2: "AUTO"}
                flap_label = flap_map.get(int(lv["FLAP_SW"]), "AUTO")
                fa["flaps"] = flap_label
                gen["switches"]["flaps"] = flap_label
            if "MASTER_ARM_SW" in lv:
                arm_label = "ARM" if int(lv["MASTER_ARM_SW"]) else "SAFE"
                fa["master_arm"] = arm_label
                gen["switches"]["master_arm"] = arm_label
            if "GEAR_LEVER" in lv:
                # FA-18C_hornet arg 226: 0 = DOWN, 1 = UP
                gear_label = "UP" if int(lv["GEAR_LEVER"]) else "DOWN"
                fa["gear"] = gear_label
                gen["switches"]["landing_gear"] = gear_label
            if "HOOK_LEVER" in lv:
                # FA-18C_hornet arg 293: 0 = DOWN, 1 = UP
                hook_label = "UP" if int(lv["HOOK_LEVER"]) else "DOWN"
                fa["hook"] = hook_label
                gen["switches"]["hook"] = hook_label
            if "UFC_ADF" in lv:
                adf_map = {0: "2", 1: "OFF", 2: "1"}
                fa["adf"] = adf_map.get(int(lv["UFC_ADF"]), "OFF")
            if "MASTER_MODE_AA_LT" in lv or "MASTER_MODE_AG_LT" in lv:
                if lv.get("MASTER_MODE_AA_LT"):
                    fa["master_mode"] = "A/A"
                elif lv.get("MASTER_MODE_AG_LT"):
                    fa["master_mode"] = "A/G"
                else:
                    fa["master_mode"] = "NAV"
            if "MASTER_CAUTION_LT" in lv:
                mc = bool(lv["MASTER_CAUTION_LT"])
                fa["alerts"]["master_caution"] = mc
                gen["lights"]["master_caution"] = mc
            if "FIRE_LEFT_LT" in lv:
                fl = bool(lv["FIRE_LEFT_LT"])
                fa["alerts"]["fire_l"] = fl
                gen["lights"]["fire_l"] = fl
            if "FIRE_RIGHT_LT" in lv:
                fr = bool(lv["FIRE_RIGHT_LT"])
                fa["alerts"]["fire_r"] = fr
                gen["lights"]["fire_r"] = fr
            if "CLIP_FCS_HOT_LT" in lv:
                fcs = bool(lv["CLIP_FCS_HOT_LT"])
                fa["alerts"]["fcs"] = fcs
                gen["lights"]["fcs"] = fcs
            if "IFEI_BINGO_TEXTURE" in lv:
                bingo = str(lv["IFEI_BINGO_TEXTURE"]).strip() == "1"
                fa["alerts"]["bingo"] = bingo
                gen["lights"]["bingo"] = bingo

        # Overlay F-16C DED lines & switches
        f16 = state["f16c"]
        for i in range(5):
            dk = f"DED_LINE_{i + 1}"
            if dk in lv:
                f16["ded_lines"][i] = str(lv[dk])[:29].ljust(25)

        if active_panel == "f16c":
            if "MASTER_ARM_SW" in lv:
                f16_arm_map = {0: "SIM", 1: "OFF", 2: "ARM"}
                f16_arm = f16_arm_map.get(int(lv["MASTER_ARM_SW"]), "OFF")
                f16["master_arm"] = f16_arm
                gen["switches"]["master_arm"] = "ARM" if f16_arm == "ARM" else "SAFE"
            if "GEAR_HANDLE" in lv:
                f16_gear = "DOWN" if int(lv["GEAR_HANDLE"]) else "UP"
                f16["gear"] = f16_gear
                gen["switches"]["landing_gear"] = f16_gear
            if "STORES_CONFIG_SW" in lv:
                f16["cat_limiter"] = "CAT III" if int(lv["STORES_CONFIG_SW"]) else "CAT I"
            if "LIGHT_MASTER_CAUTION" in lv:
                gen["lights"]["master_caution"] = bool(lv["LIGHT_MASTER_CAUTION"])

        # Generic fallback when another aircraft emits MASTER_ARM_SW / MASTER_CAUTION_LT
        if active_panel not in (None, "fa18c", "f16c"):
            if "MASTER_ARM_SW" in lv:
                gen["switches"]["master_arm"] = "ARM" if int(lv["MASTER_ARM_SW"]) else "SAFE"
            if "GEAR_LEVER" in lv:
                gen["switches"]["landing_gear"] = "UP" if int(lv["GEAR_LEVER"]) else "DOWN"
            if "MASTER_CAUTION_LT" in lv:
                gen["lights"]["master_caution"] = bool(lv["MASTER_CAUTION_LT"])

        # Overlay shared Radios panel from the active aircraft's live DCS-BIOS radio outputs
        self._overlay_live_radios(state, active_panel)

        # Overlay Switches & Lights panel extras for the F/A-18C
        if active_panel in (None, "fa18c"):
            sw = gen["switches"]
            lights = gen["lights"]
            if "CANOPY_POS" in lv:
                pos = int(lv["CANOPY_POS"])
                if pos >= int(0.95 * 65535):
                    sw["canopy"] = "OPEN"
                elif pos <= int(0.05 * 65535):
                    sw["canopy"] = "CLOSED"
                else:
                    sw["canopy"] = "TRANSIT"
            if "FUEL_DUMP_SW" in lv:
                sw["fuel_dump"] = "ON" if int(lv["FUEL_DUMP_SW"]) else "OFF"
            if "APU_CONTROL_SW" in lv:
                sw["apu"] = "ON" if int(lv["APU_CONTROL_SW"]) else "OFF"
            if "STROBE_SW" in lv:
                # DCS arg: -1 DIM, 0 OFF, +1 BRT -> DCS-BIOS 0/1/2
                sw["ext_lights"] = {0: "DIM", 1: "OFF", 2: "BRIGHT"}.get(int(lv["STROBE_SW"]), sw.get("ext_lights", "OFF"))
            if "COCKKPIT_LIGHT_MODE_SW" in lv:
                # DCS arg: -1 DAY, 0 NITE, +1 NVG -> DCS-BIOS 0/1/2
                sw["nvg_mode"] = "ON" if int(lv["COCKKPIT_LIGHT_MODE_SW"]) == 2 else "OFF"
            if "LIGHTS_TEST_SW" in lv:
                sw["lamp_test"] = bool(int(lv["LIGHTS_TEST_SW"]))
            if "FIRE_APU_LT" in lv:
                lights["apu_fire"] = bool(int(lv["FIRE_APU_LT"]))

            # F/A-18C cockpit strip extras: E-brake, LDG/TAXI lights, ECM mode
            if "EMERGENCY_PARKING_BRAKE_ROTATE" in lv:
                # DCS-BIOS output: 0 = emergency, 1 = parking, 2 = release.
                # The brake is engaged only while the handle is pulled out.
                rot = int(lv["EMERGENCY_PARKING_BRAKE_ROTATE"])
                if "EMERGENCY_PARKING_BRAKE_PULL" in lv:
                    pulled = int(lv["EMERGENCY_PARKING_BRAKE_PULL"] or 0) == 1
                else:
                    pulled = rot != 2
                if not pulled:
                    fa["e_brake"] = "REL"
                elif rot == 0:
                    fa["e_brake"] = "EMERG"
                else:
                    fa["e_brake"] = "PARK"
            if "LDG_TAXI_SW" in lv:
                fa["ldg_taxi"] = "ON" if int(lv["LDG_TAXI_SW"]) else "OFF"
            if "ECM_MODE_SW" in lv:
                # DCS-BIOS set_state 0..4 = OFF, STBY, BIT, REC, XMIT
                fa["ecm_mode"] = {0: "OFF", 1: "STBY", 2: "BIT", 3: "REC", 4: "XMIT"}.get(int(lv["ECM_MODE_SW"]), "OFF")

        self._apply_pending(state)

    def status(self) -> dict[str, Any]:
        lan_ips = get_lan_ipv4_addresses()
        detected_raw = self.udp.active_aircraft
        return {
            "app": "CockpitPad Web",
            "version": "0.4.3",
            "mode": self.mode,
            "connected_clients": len(self.clients),
            "lan_urls": [f"http://{ip}:{self.settings.port}" for ip in lan_ips],
            "local_url": f"http://localhost:{self.settings.port}",
            "dcs_bios": self.udp.status_dict(),
            "flight_export": self.flight_bridge.status_dict(),
            "dcs_live": self.dcs_live(),
            "dcs_connected": self.dcs_live(),
            "dcs_bios_install": self.dcs_bios_install,
            "profiles_loaded": sorted(self.profiles.profiles.keys()),
            "detected_aircraft": detected_raw,
            "detected_aircraft_id": resolve_dcs_aircraft_id(detected_raw),
            "aircraft_catalog": AIRCRAFT_CATALOG,
        }

    # ---------------- Live optimistic-hold helpers ----------------

    def _set_pending(self, key: str, value: Any) -> None:
        self._pending[key] = (value, time.monotonic())

    def _pending_value(self, key: str, live_value: Any) -> Any:
        item = self._pending.get(key)
        if item is None:
            return live_value
        value, ts = item
        tuning = False
        if key.startswith("radios."):
            unit = key.split(".")[1]
            task = self._radio_tune_tasks.get(unit)
            tuning = task is not None and not task.done()
        if live_value == value or ((time.monotonic() - ts) > self.pending_hold_s and not tuning):
            self._pending.pop(key, None)
            return live_value
        return value

    def _apply_pending(self, state: dict[str, Any]) -> None:
        if not self._pending:
            return
        radios = state.get("radios", {})
        for unit in ("comm1", "comm2"):
            for fld in ("volume", "preset"):
                key = f"radios.{unit}.{fld}"
                if key in self._pending and unit in radios:
                    radios[unit][fld] = self._pending_value(key, radios[unit].get(fld))
                    if fld == "preset":
                        presets = radios.get("uhf_presets" if unit == "comm1" else "vhf_presets") or []
                        if radios[unit][fld] == "MAN":
                            radios[unit]["preset_label"] = "MANUAL"
                        else:
                            idx = int(radios[unit][fld]) - 1
                            if 0 <= idx < len(presets):
                                radios[unit]["preset_label"] = presets[idx]["label"]
        gen_sw = state.get("generic", {}).get("switches", {})
        for fld in list(gen_sw.keys()):
            key = f"generic.{fld}"
            if key in self._pending:
                gen_sw[fld] = self._pending_value(key, gen_sw[fld])
        fa = state.get("fa18c", {})
        for fld in ("e_brake", "ldg_taxi", "ecm_mode", "flaps", "gear", "hook"):
            key = f"fa18c.{fld}"
            if key in self._pending and fld in fa:
                fa[fld] = self._pending_value(key, fa[fld])

    def _overlay_live_radios(self, state: dict[str, Any], active_panel: str | None) -> None:
        rmap = radio_map_for(active_panel)
        if rmap is None:
            return
        lv = self.live_values
        radios = state["radios"]
        for unit_name, presets_key in (("comm1", "uhf_presets"), ("comm2", "vhf_presets")):
            unit = radios[unit_name]
            umap = rmap.unit(unit_name)
            if umap.vol_out is not None and umap.vol_out.identifier in lv:
                unit["volume"] = pot_to_pct(lv[umap.vol_out.identifier], umap.vol_out.max_value)
            live_freq_known = False
            if umap.freq_out is not None and umap.freq_out.identifier in lv:
                freq = clean_frequency(lv[umap.freq_out.identifier])
                if freq:
                    unit["active_freq"] = freq
                    live_freq_known = True
            if umap.channel_out is not None and umap.channel_out.identifier in lv:
                ch = parse_channel(lv[umap.channel_out.identifier])
                if ch is not None:
                    unit["preset"] = ch
                    presets = radios.get(presets_key) or []
                    if 0 <= ch - 1 < len(presets):
                        unit["preset_label"] = presets[ch - 1]["label"]
                        unit["live_channel"] = str(ch)
                else:
                    raw = str(lv[umap.channel_out.identifier]).strip()
                    if raw:
                        unit["live_channel"] = raw
                        if raw.upper() in ("M", "MAN", "22"):
                            unit["preset"] = "MAN"
                            unit["preset_label"] = "MANUAL"
            if live_freq_known:
                presets = radios.get(presets_key) or []
                matched = match_preset_by_frequency(unit.get("active_freq"), presets)
                live_ch = str(unit.get("live_channel", "")).upper()
                channel_reported = umap.channel_out is not None and umap.channel_out.identifier in lv
                if matched is not None and (not channel_reported or live_ch in ("M", "MAN", "22")):
                    unit["preset"] = matched[0]
                    unit["preset_label"] = matched[1]
                elif matched is None and (not channel_reported or live_ch in ("M", "MAN", "22")):
                    # Active frequency is not saved in the preset list and the radio
                    # is in manual tuning (or reports no preset channel): show MAN.
                    unit["preset"] = "MAN"
                    unit["preset_label"] = "MANUAL"

    async def set_mode(self, new_mode: str) -> dict[str, Any]:
        if new_mode not in ("demo", "live"):
            raise ValueError("mode must be 'demo' or 'live'")
        self.mode = new_mode
        await self.broadcast(
            {
                "type": "mode_changed",
                "mode": self.mode,
                "status": self.status(),
                "state": self.get_state(),
            }
        )
        return self.status()

    async def _release_momentary(self, dcs_id: str, release_arg: str) -> None:
        try:
            await asyncio.sleep(self.momentary_release_delay)
            self.udp.send_command(dcs_id, release_arg)
        except asyncio.CancelledError:
            return
        finally:
            current = asyncio.current_task()
            if self._momentary_release_tasks.get(dcs_id) is current:
                self._momentary_release_tasks.pop(dcs_id, None)

    def _schedule_momentary_release(self, dcs_id: str, release_arg: str) -> None:
        prev = self._momentary_release_tasks.get(dcs_id)
        if prev is not None and not prev.done():
            prev.cancel()
        task = asyncio.create_task(self._release_momentary(dcs_id, release_arg))
        self._momentary_release_tasks[dcs_id] = task

    def _record_optimistic(self, panel: str, control: str) -> None:
        snap = self.demo.snapshot()
        if panel == "radios":
            unit = "comm1" if control.startswith("COMM1_") else "comm2"
            action = control.split("_", 1)[1] if "_" in control else ""
            if action == "VOL":
                self._set_pending(f"radios.{unit}.volume", snap["radios"][unit]["volume"])
            elif action.startswith("PRESET") or action == "SWAP":
                self._set_pending(f"radios.{unit}.preset", snap["radios"][unit]["preset"])
        elif panel == "generic":
            fld = {
                "MASTER_ARM": "master_arm", "LANDING_GEAR": "landing_gear", "HOOK": "hook", "FLAPS": "flaps",
                "CANOPY": "canopy", "FUEL_DUMP": "fuel_dump", "EXT_LIGHTS": "ext_lights", "APU": "apu",
                "NVG_MODE": "nvg_mode", "LAMP_TEST": "lamp_test",
            }.get(control)
            if fld and fld in snap["generic"]["switches"]:
                self._set_pending(f"generic.{fld}", snap["generic"]["switches"][fld])
        elif panel == "fa18c":
            fld = {
                "E_BRAKE": "e_brake", "LDG_TAXI": "ldg_taxi", "ECM_MODE": "ecm_mode", "FLAPS": "flaps",
                "GEAR": "gear", "HOOK": "hook",
            }.get(control)
            if fld and fld in snap["fa18c"]:
                self._set_pending(f"fa18c.{fld}", snap["fa18c"][fld])

    def _live_radio_unit_state(self, unit: str) -> dict[str, Any]:
        return self.get_state()["radios"][unit]

    def _handle_live_radio_command(self, control: str, value: Any, live_ac: str | None) -> None:
        """Route shared Radios panel commands to the active aircraft's DCS-BIOS controls."""
        unit = "comm1" if control.startswith("COMM1_") else "comm2" if control.startswith("COMM2_") else None
        if unit is None:
            return
        action = control.split("_", 1)[1]
        rmap = radio_map_for(live_ac)
        if rmap is None:
            # Unknown / unsupported aircraft (or none detected yet): fall back to the
            # static radios profile, but still scale volume percentages to 0..65535.
            if action == "VOL":
                if value is None:
                    return
                dcs_id = "UFC_COMM1_VOL" if unit == "comm1" else "UFC_COMM2_VOL"
                self.udp.send_command(dcs_id, str(pct_to_pot(value)))
                return
            if action == "PRESET_SELECT":
                return
            resolved = self.profiles.resolve_command_full("radios", control, value, live_values=self.live_values)
            if resolved:
                self.udp.send_command(resolved.dcs_id, resolved.arg)
            return

        umap = rmap.unit(unit)
        if action == "VOL":
            if value is None or umap.vol_id is None:
                return
            max_value = umap.vol_out.max_value if umap.vol_out is not None else 65535
            self.udp.send_command(umap.vol_id, str(pct_to_pot(value, max_value)))
            return

        if action in ("PRESET_INC", "PRESET_DEC"):
            arg = "INC" if action == "PRESET_INC" else "DEC"
            step_id = umap.step_id or umap.set_id
            if step_id:
                self.udp.send_command(step_id, arg)
            return

        if action == "PRESET_SELECT":
            target = parse_channel(value)
            if target is None:
                return
            self._cancel_radio_tune(unit)
            self._select_radio_preset(unit, umap, target)
            return

        if action == "SWAP":
            # Demo state has not been swapped yet: the frequency that becomes active
            # is the current standby frequency.
            snap = self.demo.snapshot()["radios"]
            target_freq = snap[unit].get("standby_freq")
            presets = snap.get("uhf_presets" if unit == "comm1" else "vhf_presets") or []
            self._tune_radio_frequency(unit, umap, live_ac, target_freq, presets)
            return

        if action in ("FREQ", "SET_FREQ"):
            if value is None:
                return
            snap = self.demo.snapshot()["radios"]
            presets = snap.get("uhf_presets" if unit == "comm1" else "vhf_presets") or []
            self._tune_radio_frequency(unit, umap, live_ac, value, presets)
            return

        # Other radio buttons (MODE / SQL / PTT): use static profile mapping only
        # when the mapped DCS-BIOS control belongs to this aircraft.
        resolved = self.profiles.resolve_command_full("radios", control, value, live_values=self.live_values)
        if resolved and live_ac in ("fa18c", "f16c"):
            self.udp.send_command(resolved.dcs_id, resolved.arg)


    def _cancel_radio_tune(self, unit: str) -> None:
        task = self._radio_tune_tasks.pop(unit, None)
        if task is not None and not task.done():
            task.cancel()

    def _live_radio_channel_number(self, unit: str, umap: Any) -> int | None:
        """Raw channel index, including F/A-18C G=21, M=22, C=23, S=24."""
        if umap.channel_out is None:
            return None
        raw = self.live_values.get(umap.channel_out.identifier)
        if raw is None:
            return None
        if isinstance(raw, (int, float)):
            n = int(raw)
            return n if n > 0 else None
        text = str(raw).strip().upper()
        if text in ("G",):
            return 21
        if text in ("M", "MAN"):
            return 22
        if text == "C":
            return 23
        if text == "S":
            return 24
        return parse_channel(text)

    def _select_radio_preset(self, unit: str, umap: Any, target: int) -> None:
        if umap.set_id:
            self.udp.send_command(umap.set_id, str(target + umap.set_offset))
            return
        if umap.step_id:
            current = self._live_radio_channel_number(unit, umap)
            if current is None:
                current = parse_channel(self._live_radio_unit_state(unit).get("preset")) or 1
            self._start_radio_steps(unit, umap.step_id, target - current)

    def _tune_radio_frequency(self, unit: str, umap: Any, live_ac: str | None, freq: Any, presets: list) -> None:
        """Tune the aircraft radio to freq: saved preset channel, or manual entry."""
        self._cancel_radio_tune(unit)
        prev_steps = self._radio_step_tasks.get(unit)
        if prev_steps is not None and not prev_steps.done():
            prev_steps.cancel()
        matched = match_preset_by_frequency(freq, presets)
        if matched is not None and (umap.set_id or umap.step_id):
            self._select_radio_preset(unit, umap, matched[0])
            return
        if live_ac == "fa18c":
            digits = frequency_to_ufc_digits(freq)
            if digits is None:
                return
            self._radio_tune_tasks[unit] = asyncio.create_task(self._run_fa18c_manual_tune(unit, umap, digits))
            return
        if umap.freq_set_id:
            text = normalize_set_frequency(freq)
            if text:
                self.udp.send_command(umap.freq_set_id, text)

    async def _pulse_ufc(self, dcs_id: str) -> None:
        self.udp.send_command(dcs_id, "1")
        try:
            await asyncio.sleep(self.ufc_press_s)
        finally:
            self.udp.send_command(dcs_id, "0")
        await asyncio.sleep(self.ufc_gap_s)

    async def _run_fa18c_manual_tune(self, unit: str, umap: Any, digits: str) -> None:
        """F/A-18C manual frequency: channel M, pull COMM knob, CLR, 6 digits, ENT."""
        pull_id = "UFC_COMM1_PULL" if unit == "comm1" else "UFC_COMM2_PULL"
        try:
            current = self._live_radio_channel_number(unit, umap)
            if umap.step_id and current is not None and current != 22:
                delta = 22 - current
                arg = "INC" if delta > 0 else "DEC"
                prev = self._radio_step_tasks.get(unit)
                if prev is not None and not prev.done():
                    prev.cancel()
                for _ in range(abs(delta)):
                    self.udp.send_command(umap.step_id, arg)
                    await asyncio.sleep(self.radio_step_delay)
                await asyncio.sleep(self.ufc_channel_settle_s)
            elif umap.step_id and current is None:
                # Channel unknown: walk toward M from the high side is unsafe.
                # Step forward enough times to reach M from channel 1 (21 steps),
                # but only if we cannot read the channel. Prefer not to spin blindly.
                pass
            await self._pulse_ufc(pull_id)
            await self._pulse_ufc("UFC_CLR")
            for d in digits:
                await self._pulse_ufc(f"UFC_{d}")
            await self._pulse_ufc("UFC_ENT")
        except asyncio.CancelledError:
            return
        finally:
            if self._radio_tune_tasks.get(unit) is asyncio.current_task():
                self._radio_tune_tasks.pop(unit, None)

    def _start_radio_steps(self, unit: str, step_id: str, delta: int) -> None:
        prev = self._radio_step_tasks.get(unit)
        if prev is not None and not prev.done():
            prev.cancel()
        if delta == 0:
            return
        self._radio_step_tasks[unit] = asyncio.create_task(self._run_radio_steps(unit, step_id, delta))

    async def _run_radio_steps(self, unit: str, step_id: str, delta: int) -> None:
        arg = "INC" if delta > 0 else "DEC"
        try:
            for i in range(abs(delta)):
                self.udp.send_command(step_id, arg)
                if i < abs(delta) - 1:
                    await asyncio.sleep(self.radio_step_delay)
        except asyncio.CancelledError:
            return
        finally:
            if self._radio_step_tasks.get(unit) is asyncio.current_task():
                self._radio_step_tasks.pop(unit, None)

    def _handle_live_generic_fa18c(self, control: str, value: Any) -> None:
        """Switches & Lights commands for the F/A-18C with exact DCS-BIOS values."""
        lv = self.live_values
        gen = self.get_state()["generic"]["switches"]

        if control == "FLAPS":
            if value in ("FULL", "HALF", "AUTO"):
                arg = {"FULL": "0", "HALF": "1", "AUTO": "2"}[value]
            elif "FLAP_SW" in lv:
                # Cycle AUTO(2) -> HALF(1) -> FULL(0) -> AUTO(2)
                arg = {2: "1", 1: "0", 0: "2"}.get(int(lv["FLAP_SW"]), "1")
            else:
                seq = ["AUTO", "HALF", "FULL"]
                cur = gen.get("flaps", "AUTO")
                nxt = seq[(seq.index(cur) + 1) % 3] if cur in seq else "HALF"
                arg = {"FULL": "0", "HALF": "1", "AUTO": "2"}[nxt]
            self.udp.send_command("FLAP_SW", arg)
            return

        if control == "CANOPY":
            # CANOPY_SW set_state: 0 = CLOSE, 1 = HOLD, 2 = OPEN (OPEN is magnetically held)
            if value in ("OPEN",):
                want_open = True
            elif value in ("CLOSE", "CLOSED"):
                want_open = False
            elif "CANOPY_POS" in lv:
                want_open = int(lv["CANOPY_POS"]) < int(0.5 * 65535)
            else:
                want_open = gen.get("canopy", "CLOSED") != "OPEN"
            if self._canopy_release_task is not None and not self._canopy_release_task.done():
                self._canopy_release_task.cancel()
                self._canopy_release_task = None
            if want_open:
                self.udp.send_command("CANOPY_SW", "2")
            else:
                # CLOSE is spring-loaded: hold it, then return to HOLD after the canopy travels.
                self.udp.send_command("CANOPY_SW", "0")
                self._canopy_release_task = asyncio.create_task(self._release_canopy_hold())
            return

        if control == "NVG_MODE":
            # Interior MODE switch: DCS-BIOS 0 = DAY, 1 = NITE, 2 = NVG
            if value in ("ON", "OFF"):
                arg = "2" if value == "ON" else "1"
            elif "COCKKPIT_LIGHT_MODE_SW" in lv:
                arg = "1" if int(lv["COCKKPIT_LIGHT_MODE_SW"]) == 2 else "2"
            else:
                arg = "1" if gen.get("nvg_mode") == "ON" else "2"
            self.udp.send_command("COCKKPIT_LIGHT_MODE_SW", arg)
            return

        if control == "EXT_LIGHTS":
            self.udp.send_command("STROBE_SW", "INC")
            return

        resolved = self.profiles.resolve_command_full("generic", control, value, live_values=self.live_values)
        if resolved:
            self.udp.send_command(resolved.dcs_id, resolved.arg)
            if resolved.momentary:
                self._schedule_momentary_release(resolved.dcs_id, resolved.release_arg)

    async def _release_canopy_hold(self) -> None:
        try:
            await asyncio.sleep(self.canopy_close_hold_s)
            self.udp.send_command("CANOPY_SW", "1")
        except asyncio.CancelledError:
            return

    async def handle_ws_command(self, panel: str, control: str, value: Any = None) -> None:
        if panel == "radios" and control in ("SYNC_PRESETS", "STOP_SYNC"):
            if control == "STOP_SYNC":
                self.stop_preset_sync()
            else:
                self.start_preset_sync(value)
            await self.broadcast({"type": "state_update", "mode": self.mode, "panel": panel, "state": self.get_state(), "status": self.status()})
            return
        if self.mode == "live":
            live_ac = self._active_output_panel or resolve_dcs_aircraft_id(self.udp.active_aircraft)
            if panel == "radios":
                self._handle_live_radio_command(control, value, live_ac)
            elif panel == "generic" and live_ac in (None, "fa18c") and control != "TOGGLE_FAULT":
                self._handle_live_generic_fa18c(control, value)
            elif panel == "fa18c" and control == "E_BRAKE":
                pass  # E-Brake is a read-only live indicator; never command DCS.
            else:
                resolved = self.profiles.resolve_command_full(panel, control, value, live_values=self.live_values)
                if resolved:
                    self.udp.send_command(resolved.dcs_id, resolved.arg)
                    if resolved.momentary:
                        self._schedule_momentary_release(resolved.dcs_id, resolved.release_arg)
                else:
                    self.udp.send_command(control, "1" if value is None else value)
            # Reflect locally for immediate UI feedback; live DCS-BIOS readback overrides it
            # once the sim echoes the new state (optimistic values are held briefly).
            readonly_ebrake = panel == "fa18c" and control == "E_BRAKE"
            if not readonly_ebrake and (panel in ("radios", "generic", "fa18c") or not self.udp.is_receiving_live_data):
                self.demo.handle_command(panel, control, value)
                if self.udp.is_receiving_live_data:
                    self._record_optimistic(panel, control)
            await self.broadcast(
                {
                    "type": "state_update",
                    "mode": self.mode,
                    "panel": panel,
                    "state": self.get_state(),
                    "status": self.status(),
                }
            )
            return

        # Demo mode: handle landing gear realistic transit transition
        if panel == "generic" and control == "LANDING_GEAR" and value is None:
            current = self.demo._switches["landing_gear"]
            target = "UP" if current == "DOWN" else "DOWN"
            self.demo.handle_command("generic", "LANDING_GEAR", "TRANSIT")
            await self.broadcast(
                {
                    "type": "state_update",
                    "mode": self.mode,
                    "panel": "generic",
                    "state": self.get_state(),
                }
            )
            asyncio.create_task(self._complete_gear_transit(target))
            return

        self.demo.handle_command(panel, control, value)
        await self.broadcast(
            {
                "type": "state_update",
                "mode": self.mode,
                "panel": panel,
                "state": self.get_state(),
            }
        )

    async def _complete_gear_transit(self, target: str) -> None:
        await asyncio.sleep(0.85)
        if self.demo._switches["landing_gear"] == "TRANSIT":
            self.demo.handle_command("generic", "LANDING_GEAR", target)
            await self.broadcast(
                {
                    "type": "state_update",
                    "mode": self.mode,
                    "panel": "generic",
                    "state": self.get_state(),
                }
            )

    # ---------------- Radio preset learning, sync, and server profiles ----------------

    def _preset_list(self, unit: str) -> list[dict[str, Any]]:
        return self.demo.comm1_presets if unit == "comm1" else self.demo.comm2_presets

    def _learn_preset(self, unit: str, channel: int, freq: str) -> bool:
        if not (1 <= channel <= 20):
            return False
        presets = self._preset_list(unit)
        for p in presets:
            if int(p["ch"]) != channel:
                continue
            if p.get("learned") and normalize_mhz(p.get("freq")) == freq:
                return False
            default = next((d for d in self._preset_defaults[unit] if int(d["ch"]) == channel), None)
            changed = default is None or normalize_mhz(default["freq"]) != freq
            p["freq"] = freq
            p["learned"] = True
            if changed:
                p["label"] = learned_label(channel, freq)
            elif default is not None:
                p["label"] = default["label"]
            return True
        return False

    def _unit_live_frequency(self, unit: str, umap: Any, prefer_scratchpad: bool = False) -> str | None:
        lv = self.live_values
        if prefer_scratchpad:
            freq = normalize_mhz(lv.get("UFC_SCRATCHPAD_NUMBER_DISPLAY"))
            if freq:
                return freq
        if umap.freq_out is not None and umap.freq_out.identifier in lv:
            freq = normalize_mhz(lv[umap.freq_out.identifier])
            if freq:
                return freq
        if umap.freq_num_out is not None and umap.freq_num_out.identifier in lv:
            try:
                raw = int(lv[umap.freq_num_out.identifier])
            except (TypeError, ValueError):
                raw = 0
            if raw > 0:
                # F/A-18C COMM1_FREQ exports get_frequency() / 10000, i.e. MHz * 100.
                return normalize_mhz(f"{raw / 100:.3f}")
        if not prefer_scratchpad:
            freq = normalize_mhz(lv.get("UFC_SCRATCHPAD_NUMBER_DISPLAY"))
            if freq:
                return freq
        return None

    def _learn_live_presets(self) -> None:
        live_ac = self._active_output_panel or resolve_dcs_aircraft_id(self.udp.active_aircraft)
        rmap = radio_map_for(live_ac)
        if rmap is None:
            return
        now = time.monotonic()
        for unit in ("comm1", "comm2"):
            umap = rmap.unit(unit)
            channel = self._live_radio_channel_number(unit, umap)
            if channel is None or not (1 <= channel <= 20):
                continue
            pulled = False
            if umap.pull_out is not None:
                try:
                    pulled = int(self.live_values.get(umap.pull_out.identifier) or 0) == 1
                except (TypeError, ValueError):
                    pulled = False
                if pulled:
                    self._pull_seen_at[unit] = now
                elif now - self._pull_seen_at.get(unit, -1e9) < 2.0:
                    pulled = True
            direct = None
            if umap.freq_out is not None:
                direct = normalize_mhz(self.live_values.get(umap.freq_out.identifier))
            if direct is None and umap.freq_num_out is not None:
                direct = self._unit_live_frequency(unit, umap)
            if direct:
                self._learn_preset(unit, channel, direct)
            elif pulled and live_ac == "fa18c":
                scratch = normalize_mhz(self.live_values.get("UFC_SCRATCHPAD_NUMBER_DISPLAY"))
                if scratch:
                    self._learn_preset(unit, channel, scratch)

    def start_preset_sync(self, value: Any = None) -> None:
        if self._sync_task is not None and not self._sync_task.done():
            return
        which = str(value or "both").lower()
        units = ["comm1", "comm2"] if which in ("both", "all", "") else [which]
        units = [u for u in units if u in ("comm1", "comm2")]
        if not units:
            units = ["comm1", "comm2"]
        self._sync_cancel = False
        self.sync_status = {"running": True, "unit": units[0], "channel": 0, "total": 20, "message": "SYNCING…"}
        self._sync_task = asyncio.create_task(self._run_preset_sync(units))

    def stop_preset_sync(self) -> None:
        self._sync_cancel = True

    async def _broadcast_state(self) -> None:
        await self.broadcast({"type": "state_update", "mode": self.mode, "state": self.get_state(), "status": self.status()})

    async def _run_preset_sync(self, units: list[str]) -> None:
        try:
            for unit in units:
                if self._sync_cancel:
                    break
                if self.mode == "live":
                    await self._sync_live_unit(unit)
                else:
                    await self._sync_demo_unit(unit)
        except asyncio.CancelledError:
            self._sync_cancel = True
        finally:
            done = "SYNC STOPPED" if self._sync_cancel else "PRESETS SYNCED"
            self.sync_status = {"running": False, "unit": None, "channel": 0, "total": 20, "message": done}
            self._sync_task = None
            await self._broadcast_state()

    async def _sync_demo_unit(self, unit: str) -> None:
        for ch in range(1, 21):
            if self._sync_cancel:
                return
            self.sync_status.update(
                running=True,
                unit=unit,
                channel=ch,
                message=f"SYNCING {unit.upper()} CH {ch}/20…",
            )
            preset = next(p for p in self._preset_list(unit) if int(p["ch"]) == ch)
            preset["learned"] = True
            await self._broadcast_state()
            await asyncio.sleep(self.sync_step_delay)

    def _step_channel(self, umap: Any, delta: int) -> None:
        if delta == 0 or not umap.step_id:
            return
        arg = "INC" if delta > 0 else "DEC"
        for _ in range(abs(delta)):
            self.udp.send_command(umap.step_id, arg)

    async def _goto_channel(self, unit: str, umap: Any, target: int) -> bool:
        if umap.set_id and 1 <= target <= 20:
            self.udp.send_command(umap.set_id, str(target + umap.set_offset))
            await asyncio.sleep(self.sync_step_delay)
            return True
        if not umap.step_id:
            return False
        current = self._live_radio_channel_number(unit, umap)
        if current is None:
            return False
        delta = target - current
        arg = "INC" if delta > 0 else "DEC"
        for _ in range(abs(delta)):
            self.udp.send_command(umap.step_id, arg)
            await asyncio.sleep(self.sync_step_delay)
        # Wait until readback matches, with a small extra settle.
        deadline = time.monotonic() + max(0.4, self.sync_poll_s)
        while time.monotonic() < deadline:
            if self._live_radio_channel_number(unit, umap) == target:
                return True
            await asyncio.sleep(0.05)
        return self._live_radio_channel_number(unit, umap) == target

    async def _read_channel_frequency(self, unit: str, umap: Any, live_ac: str | None) -> str | None:
        pull_id = None
        if live_ac == "fa18c":
            pull_id = "UFC_COMM1_PULL" if unit == "comm1" else "UFC_COMM2_PULL"
            self.udp.send_command(pull_id, "1")
            await asyncio.sleep(self.ufc_press_s)
            self.udp.send_command(pull_id, "0")
        deadline = time.monotonic() + self.sync_poll_s
        found = None
        while True:
            if live_ac == "fa18c":
                found = normalize_mhz(self.live_values.get("UFC_SCRATCHPAD_NUMBER_DISPLAY"))
            if not found:
                found = self._unit_live_frequency(unit, umap)
            if found or time.monotonic() >= deadline:
                break
            await asyncio.sleep(0.05)
        return found

    async def _sync_live_unit(self, unit: str) -> None:
        live_ac = self._active_output_panel or resolve_dcs_aircraft_id(self.udp.active_aircraft)
        rmap = radio_map_for(live_ac)
        if rmap is None:
            return
        umap = rmap.unit(unit)
        original = self._live_radio_channel_number(unit, umap)
        try:
            for ch in range(1, 21):
                if self._sync_cancel:
                    break
                self.sync_status.update(
                    running=True,
                    unit=unit,
                    channel=ch,
                    message=f"SYNCING {unit.upper()} CH {ch}/20…",
                )
                await self._goto_channel(unit, umap, ch)
                freq = await self._read_channel_frequency(unit, umap, live_ac)
                if freq:
                    self._learn_preset(unit, ch, freq)
                await self._broadcast_state()
        finally:
            if original is not None:
                await self._goto_channel(unit, umap, original)

    def save_preset_profile(self, name: str) -> str:
        clean = " ".join(str(name or "").split())[:40]
        if not clean:
            raise ValueError("profile name required")
        self.preset_store.save(
            clean,
            [dict(p) for p in self.demo.comm1_presets],
            [dict(p) for p in self.demo.comm2_presets],
        )
        self.active_preset_profile = clean
        return clean

    def load_preset_profile(self, name: str) -> bool:
        profile = self.preset_store.get(str(name))
        if not profile:
            return False
        for unit, key in (("comm1", "comm1"), ("comm2", "comm2")):
            rows = profile.get(key) or []
            target = self._preset_list(unit)
            by_ch = {int(r["ch"]): r for r in rows if "ch" in r}
            for p in target:
                src = by_ch.get(int(p["ch"]))
                if src:
                    p["freq"] = str(src.get("freq", p["freq"]))
                    p["label"] = str(src.get("label", p["label"]))
                    p["learned"] = bool(src.get("learned", True))
        self.active_preset_profile = str(name)
        return True

    def delete_preset_profile(self, name: str) -> bool:
        ok = self.preset_store.delete(str(name))
        if ok and self.active_preset_profile == str(name):
            self.active_preset_profile = None
        return ok

    def reset_preset_tables(self) -> None:
        self.demo.comm1_presets = default_presets(UHF_PRESETS)
        self.demo.comm2_presets = default_presets(VHF_PRESETS)
        self.active_preset_profile = None

    async def broadcast(self, message: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for ws in list(self.clients):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or Settings()
    hub = CockpitPadHub(cfg)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await hub.start()
        try:
            yield
        finally:
            await hub.stop()

    app = FastAPI(title="CockpitPad Web", version="0.4.3", lifespan=lifespan)
    app.state.hub = hub


    @app.get("/api/radio-presets")
    async def api_radio_presets() -> dict[str, Any]:
        state = hub.get_state()["radios"]
        return {
            "profiles": hub.preset_store.names(),
            "active": hub.active_preset_profile,
            "comm1": state["comm1"].get("presets"),
            "comm2": state["comm2"].get("presets"),
        }

    @app.post("/api/radio-presets")
    async def api_save_radio_presets(payload: dict[str, Any]) -> JSONResponse:
        try:
            name = hub.save_preset_profile(str(payload.get("name", "")))
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"error": str(exc)})
        await hub.broadcast({"type": "state_update", "mode": hub.mode, "state": hub.get_state(), "status": hub.status()})
        return JSONResponse(content={"ok": True, "name": name, "profiles": hub.preset_store.names()})

    @app.post("/api/radio-presets/load")
    async def api_load_radio_presets(payload: dict[str, Any]) -> JSONResponse:
        name = str(payload.get("name", ""))
        if not hub.load_preset_profile(name):
            return JSONResponse(status_code=404, content={"error": "profile not found"})
        await hub.broadcast({"type": "state_update", "mode": hub.mode, "state": hub.get_state(), "status": hub.status()})
        return JSONResponse(content={"ok": True, "name": name})

    @app.post("/api/radio-presets/reset")
    async def api_reset_radio_presets() -> dict[str, Any]:
        hub.reset_preset_tables()
        await hub.broadcast({"type": "state_update", "mode": hub.mode, "state": hub.get_state(), "status": hub.status()})
        return {"ok": True}

    @app.delete("/api/radio-presets/{name}")
    async def api_delete_radio_presets(name: str) -> JSONResponse:
        if not hub.delete_preset_profile(name):
            return JSONResponse(status_code=404, content={"error": "profile not found"})
        await hub.broadcast({"type": "state_update", "mode": hub.mode, "state": hub.get_state(), "status": hub.status()})
        return JSONResponse(content={"ok": True, "profiles": hub.preset_store.names()})

    @app.get("/api/status")
    async def api_status() -> dict[str, Any]:
        return hub.status()

    @app.get("/api/state")
    async def api_state() -> dict[str, Any]:
        return {"mode": hub.mode, "state": hub.get_state()}

    @app.post("/api/mode")
    async def api_set_mode(req: ModeRequest) -> JSONResponse:
        if req.mode not in ("demo", "live"):
            return JSONResponse(status_code=400, content={"error": "mode must be 'demo' or 'live'"})
        status = await hub.set_mode(req.mode)
        return JSONResponse(content=status)

    @app.post("/api/flight/demo-phase")
    async def api_flight_demo_phase(req: DemoPhaseRequest) -> JSONResponse:
        if req.phase.strip().lower() not in ("parked", "flying"):
            return JSONResponse(status_code=400, content={"error": "phase must be 'parked' or 'flying'"})
        flight = await hub.handle_flight_action("set_demo_phase", {"phase": req.phase})
        return JSONResponse(content=flight)

    @app.post("/api/flight/waypoint")
    async def api_flight_waypoint(req: WaypointRequest) -> JSONResponse:
        if req.index is not None:
            flight = await hub.handle_flight_action("set_waypoint", {"index": req.index})
        else:
            flight = await hub.handle_flight_action("cycle_waypoint", {"delta": req.delta or 1})
        return JSONResponse(content=flight)

    @app.websocket("/ws")
    async def ws_endpoint(websocket: WebSocket) -> None:
        await websocket.accept()
        hub.clients.add(websocket)
        try:
            await websocket.send_json(
                {
                    "type": "snapshot",
                    "mode": hub.mode,
                    "status": hub.status(),
                    "state": hub.get_state(),
                }
            )
            while True:
                msg = await websocket.receive_json()
                mtype = msg.get("type")
                if mtype == "command":
                    await hub.handle_ws_command(
                        panel=str(msg.get("panel", "")),
                        control=str(msg.get("control", "")),
                        value=msg.get("value"),
                    )
                elif mtype == "set_mode":
                    new_mode = str(msg.get("mode", "demo"))
                    if new_mode in ("demo", "live"):
                        await hub.set_mode(new_mode)
                elif mtype == "flight_action":
                    action = str(msg.get("action", ""))
                    if action:
                        try:
                            await hub.handle_flight_action(action, msg)
                        except ValueError:
                            pass
                elif mtype == "ping":
                    await websocket.send_json({"type": "pong"})
        except WebSocketDisconnect:
            pass
        finally:
            hub.clients.discard(websocket)

    frontend_dir = cfg.frontend_dir
    if frontend_dir.is_dir():
        app.mount("/css", StaticFiles(directory=str(frontend_dir / "css")), name="css")
        app.mount("/js", StaticFiles(directory=str(frontend_dir / "js")), name="js")

        @app.get("/manifest.json")
        async def manifest() -> FileResponse:
            return FileResponse(str(frontend_dir / "manifest.json"), media_type="application/manifest+json")

        @app.get("/")
        async def index() -> FileResponse:
            return FileResponse(str(frontend_dir / "index.html"))

    return app


app = create_app()
