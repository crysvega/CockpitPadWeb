"""Flight phase detection, waypoint navigation math, UDP export receiver, and Demo flight sim.

Drives CockpitPad Web's adaptive Checklist / Moving Map view without modifying DCS-BIOS.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import time
from dataclasses import dataclass, field
from typing import Any, Callable

logger = logging.getLogger("cockpitpad.flight")

EARTH_RADIUS_KM = 6371.0
MS_TO_KT = 1.9438444924406


# ---------------------------------------------------------------------------
# Navigation & Flight Phase Math
# ---------------------------------------------------------------------------

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometers between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_KM * c


def initial_bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial true bearing in degrees [0, 360) from point 1 to point 2."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dlam = math.radians(lon2 - lon1)
    y = math.sin(dlam) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlam)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def relative_turn_deg(heading_deg: float, target_bearing_deg: float) -> float:
    """Signed shortest turn angle in degrees (-180, 180]. Negative = Left, Positive = Right."""
    diff = (target_bearing_deg - heading_deg + 540.0) % 360.0 - 180.0
    if diff == -180.0:
        return 180.0
    return diff


def format_turn_instruction(heading_deg: float, target_bearing_deg: float, distance_km: float) -> dict[str, Any]:
    """Return structured turn cue matching the HUD nav header (Left/Right/On course/Here)."""
    if distance_km < 0.25:
        return {"direction": "here", "degrees": 0, "text": "Here"}
    diff = relative_turn_deg(heading_deg, target_bearing_deg)
    deg = int(round(abs(diff)))
    if deg <= 2:
        return {"direction": "ahead", "degrees": 0, "text": "On course"}
    if diff < 0:
        return {"direction": "left", "degrees": deg, "text": f"Left {deg}°"}
    return {"direction": "right", "degrees": deg, "text": f"Right {deg}°"}


def format_eta(distance_km: float, speed_kt: float) -> str:
    """Human-readable ETA string when airborne/moving."""
    if speed_kt < 30.0 or distance_km < 0.25:
        return ""
    speed_kmh = speed_kt * 1.852
    mins = (distance_km / speed_kmh) * 60.0
    if mins < 1.0:
        return "under 1 min"
    if mins < 60.0:
        return f"{int(round(mins))} min"
    hrs = int(mins // 60)
    rem = int(round(mins % 60))
    return f"{hrs}h {rem}m"


def detect_flight_phase(
    alt_agl_m: float,
    ias_ms: float,
    gear_down: bool | None = None,
    prev_phase: str = "parked",
) -> str:
    """Determine 'parked' vs 'flying' with hysteresis to avoid jitter during taxi/touchdown."""
    if prev_phase == "flying":
        # Stay flying until clearly slow and on the ground.
        if alt_agl_m < 4.5 and ias_ms < 12.8:
            return "parked"
        return "flying"
    # Currently parked -> transition to flying once airborne or past liftoff speed.
    if alt_agl_m >= 6.0 or ias_ms >= 33.0:
        return "flying"
    if gear_down is False and alt_agl_m >= 3.0:
        return "flying"
    return "parked"


# ---------------------------------------------------------------------------
# Checklist Auto-Completion Signal Evaluator
# ---------------------------------------------------------------------------

def evaluate_checklist_signals(
    telemetry: dict[str, Any],
    cockpit_state: dict[str, Any] | None = None,
    live_values: dict[str, Any] | None = None,
    phase: str = "parked",
) -> dict[str, bool]:
    """Compute boolean checklist completion signals from Export UDP + DCS-BIOS state."""
    cs = cockpit_state or {}
    lv = live_values or {}
    gen_sw = (cs.get("generic") or {}).get("switches") or {}
    fa = cs.get("fa18c") or {}

    rpm_l = float(telemetry.get("rpm_left") or 0.0)
    rpm_r = float(telemetry.get("rpm_right") or 0.0)
    gear = telemetry.get("gear")
    flaps = telemetry.get("flaps")
    canopy = telemetry.get("canopy")
    ias_ms = float(telemetry.get("ias_ms") or 0.0)

    canopy_closed = False
    if canopy is not None:
        canopy_closed = float(canopy) <= 0.1
    if gen_sw.get("canopy") == "CLOSED":
        canopy_closed = True

    apu_on = gen_sw.get("apu") == "ON" or int(lv.get("APU_CONTROL_SW") or 0) == 1
    battery_on = (
        int(lv.get("BATTERY_SW") or 0) > 0
        or int(lv.get("MAIN_PWR_SW") or 0) > 0
        or int(lv.get("EPP_BATTERY_PWR") or 0) > 0
        or apu_on
        or rpm_l >= 15.0
        or rpm_r >= 15.0
    )

    left_eng = rpm_l >= 60.0
    right_eng = rpm_r >= 60.0
    engines_running = left_eng and (right_eng if rpm_r > 0.0 or telemetry.get("twin_engine", True) else True)
    if not telemetry.get("twin_engine", True):
        engines_running = left_eng or right_eng

    flaps_set = (flaps is not None and float(flaps) >= 0.15) or gen_sw.get("flaps") in ("HALF", "FULL")
    parking_brake_off = fa.get("e_brake") == "REL" or ias_ms >= 2.0

    gear_up = (gear is not None and float(gear) <= 0.1) or gen_sw.get("landing_gear") == "UP"
    gear_down = (gear is not None and float(gear) >= 0.9) or gen_sw.get("landing_gear") == "DOWN"

    master_arm_on = gen_sw.get("master_arm") == "ARM"
    ext_lights_on = gen_sw.get("ext_lights") in ("DIM", "BRIGHT", "ON")

    return {
        "battery_on": bool(battery_on),
        "canopy_closed": bool(canopy_closed),
        "apu_on": bool(apu_on),
        "left_engine_started": bool(left_eng),
        "right_engine_started": bool(right_eng),
        "engines_running": bool(engines_running),
        "flaps_set": bool(flaps_set),
        "parking_brake_off": bool(parking_brake_off),
        "gear_up": bool(gear_up),
        "gear_down": bool(gear_down),
        "master_arm_on": bool(master_arm_on),
        "ext_lights_on": bool(ext_lights_on),
        "airborne": phase == "flying",
    }


# ---------------------------------------------------------------------------
# Demo Flight Simulator (Parked <-> Flying with Caucasus 4-WP Route)
# ---------------------------------------------------------------------------

DEMO_ROUTE: list[dict[str, Any]] = [
    {"index": 0, "name": "Home Base (Batumi)", "lat": 41.6103, "lon": 41.5997, "alt_m": 10.0, "is_home": True},
    {"index": 1, "name": "Ingress Coast", "lat": 41.7620, "lon": 41.6780, "alt_m": 1200.0, "is_home": False},
    {"index": 2, "name": "IP Kobuleti", "lat": 41.8850, "lon": 41.5120, "alt_m": 1500.0, "is_home": False},
    {"index": 3, "name": "Target Area", "lat": 41.8150, "lon": 41.3200, "alt_m": 1400.0, "is_home": False},
    {"index": 4, "name": "Egress Point", "lat": 41.6750, "lon": 41.4350, "alt_m": 1100.0, "is_home": False},
]


class DemoFlightSimulator:
    """Provides realistic Parked (Cold Start) and Flying (Moving Map) states in Demo mode."""

    def __init__(self) -> None:
        self.phase: str = "parked"
        self.active_waypoint_index: int = 1
        self.waypoints: list[dict[str, Any]] = [dict(wp) for wp in DEMO_ROUTE]
        self._last_tick: float = time.monotonic()
        # Start parked on the Batumi ramp
        self.lat: float = self.waypoints[0]["lat"]
        self.lon: float = self.waypoints[0]["lon"]
        self.hdg_deg: float = 10.0
        self.alt_agl_m: float = 0.0
        self.ias_ms: float = 0.0
        self.rpm_left: float = 71.0
        self.rpm_right: float = 0.0
        self.gear: float = 1.0
        self.flaps: float = 0.0
        self.canopy: float = 0.0

    def set_phase(self, phase: str) -> str:
        phase = phase.strip().lower()
        if phase not in ("parked", "flying"):
            raise ValueError(f"Unsupported demo phase: {phase}")
        self.phase = phase
        self._last_tick = time.monotonic()
        if phase == "parked":
            self.lat = self.waypoints[0]["lat"]
            self.lon = self.waypoints[0]["lon"]
            self.hdg_deg = 10.0
            self.alt_agl_m = 0.0
            self.ias_ms = 0.0
            self.rpm_left = 71.0
            self.rpm_right = 0.0
            self.gear = 1.0
            self.flaps = 0.0
            self.canopy = 0.0
            self.active_waypoint_index = 1
        else:
            # Place aircraft en route between WP1 and WP2 so the map immediately looks alive
            self.lat = 41.8050
            self.lon = 41.6150
            self.active_waypoint_index = 2
            wp = self._current_waypoint()
            self.hdg_deg = (initial_bearing_deg(self.lat, self.lon, wp["lat"], wp["lon"]) + 15.0) % 360.0
            self.alt_agl_m = 1400.0
            self.ias_ms = 170.0  # ~330 kt
            self.rpm_left = 92.0
            self.rpm_right = 92.0
            self.gear = 0.0
            self.flaps = 0.0
            self.canopy = 0.0
        return self.phase

    def _current_waypoint(self) -> dict[str, Any]:
        for wp in self.waypoints:
            if wp["index"] == self.active_waypoint_index:
                return wp
        return self.waypoints[min(1, len(self.waypoints) - 1)]

    def set_waypoint(self, index: int) -> int:
        valid = [wp["index"] for wp in self.waypoints]
        if not valid:
            return 0
        if index in valid:
            self.active_waypoint_index = index
        return self.active_waypoint_index

    def cycle_waypoint(self, delta: int = 1) -> int:
        valid = [wp["index"] for wp in self.waypoints if not wp.get("is_home")]
        if not valid:
            return 0
        if self.active_waypoint_index not in valid:
            self.active_waypoint_index = valid[0] if delta >= 0 else valid[-1]
            return self.active_waypoint_index
        pos = valid.index(self.active_waypoint_index)
        self.active_waypoint_index = valid[(pos + delta) % len(valid)]
        return self.active_waypoint_index

    def step(self, dt: float | None = None) -> None:
        now = time.monotonic()
        if dt is None:
            dt = min(1.0, max(0.0, now - self._last_tick))
        self._last_tick = now
        if self.phase != "flying" or dt <= 0.0:
            return

        target = self._current_waypoint()
        dist_km = haversine_km(self.lat, self.lon, target["lat"], target["lon"])
        if dist_km < 1.2:
            self.cycle_waypoint(1)
            target = self._current_waypoint()

        desired_brg = initial_bearing_deg(self.lat, self.lon, target["lat"], target["lon"])
        turn = relative_turn_deg(self.hdg_deg, desired_brg)
        max_turn = 14.0 * dt  # smooth 14 deg/sec turn rate
        self.hdg_deg = (self.hdg_deg + max(-max_turn, min(max_turn, turn))) % 360.0

        # Advance position along heading
        dist_step_km = (self.ias_ms * dt) / 1000.0
        rad_hdg = math.radians(self.hdg_deg)
        dlat = (dist_step_km * math.cos(rad_hdg)) / 111.32
        dlon = (dist_step_km * math.sin(rad_hdg)) / (111.32 * max(0.2, math.cos(math.radians(self.lat))))
        self.lat += dlat
        self.lon += dlon

    def telemetry_dict(self) -> dict[str, Any]:
        return {
            "aircraft": "Demo",
            "ias_ms": self.ias_ms,
            "alt_agl_m": self.alt_agl_m,
            "hdg_deg": self.hdg_deg,
            "lat": self.lat,
            "lon": self.lon,
            "rpm_left": self.rpm_left,
            "rpm_right": self.rpm_right,
            "gear": self.gear,
            "flaps": self.flaps,
            "canopy": self.canopy,
            "waypoints": self.waypoints,
        }


# ---------------------------------------------------------------------------
# Async UDP Receiver for CockpitPadExport.lua
# ---------------------------------------------------------------------------

class _FlightExportProtocol(asyncio.DatagramProtocol):
    def __init__(self, on_packet: Callable[[bytes], None]) -> None:
        self._on_packet = on_packet

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        self._on_packet(data)


class FlightTelemetryBridge:
    """Listens on local UDP (default 127.0.0.1:5012) for CockpitPadExport.lua JSON packets."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 5012,
        on_update: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.on_update = on_update
        self._transport: asyncio.DatagramTransport | None = None
        self.listening: bool = False
        self.bind_error: str | None = None
        self.packet_count: int = 0
        self.last_packet_at: float = 0.0
        self.latest: dict[str, Any] = {}
        self.waypoints: list[dict[str, Any]] = []
        self.home: dict[str, Any] | None = None
        self.active_waypoint_index: int = 1
        self.phase: str = "parked"

    @property
    def receiving(self) -> bool:
        return self.packet_count > 0 and (time.monotonic() - self.last_packet_at) < 3.0

    async def start(self) -> None:
        if self._transport is not None:
            return
        loop = asyncio.get_running_loop()
        try:
            transport, _ = await loop.create_datagram_endpoint(
                lambda: _FlightExportProtocol(self.handle_packet),
                local_addr=(self.host, self.port),
            )
            self._transport = transport
            self.listening = True
            self.bind_error = None
        except OSError as exc:
            self.listening = False
            self.bind_error = str(exc)
            logger.warning("Flight export UDP bind failed on %s:%s: %s", self.host, self.port, exc)

    async def stop(self) -> None:
        if self._transport is not None:
            self._transport.close()
            self._transport = None
        self.listening = False

    def handle_packet(self, data: bytes) -> None:
        try:
            pkt = json.loads(data.decode("utf-8", errors="replace"))
        except Exception:
            return
        if not isinstance(pkt, dict):
            return

        self.packet_count += 1
        self.last_packet_at = time.monotonic()

        # Store waypoints when present; keep previous waypoints when null (sent every 2s).
        raw_wps = pkt.get("waypoints")
        if isinstance(raw_wps, list) and len(raw_wps) > 0:
            parsed: list[dict[str, Any]] = []
            for i, wp in enumerate(raw_wps):
                if not isinstance(wp, dict):
                    continue
                lat = float(wp.get("lat") or 0.0)
                lon = float(wp.get("lon") or 0.0)
                idx = int(wp.get("index", i))
                parsed.append(
                    {
                        "index": idx,
                        "name": str(wp.get("name") or ("Home" if i == 0 else f"WP {idx}")),
                        "lat": lat,
                        "lon": lon,
                        "alt_m": float(wp.get("alt_m") or 0.0),
                        "is_home": i == 0,
                    }
                )
            if parsed:
                self.waypoints = parsed
                self.home = parsed[0]
                non_home = [w["index"] for w in parsed if not w["is_home"]]
                if non_home and self.active_waypoint_index != 0 and self.active_waypoint_index not in non_home:
                    self.active_waypoint_index = non_home[0]

        # If server blocked LoGetRoute, record initial spawn position as Home
        lat = float(pkt.get("lat") or 0.0)
        lon = float(pkt.get("lon") or 0.0)
        if self.home is None and (abs(lat) > 0.001 or abs(lon) > 0.001):
            self.home = {"index": 0, "name": "Home", "lat": lat, "lon": lon, "alt_m": 0.0, "is_home": True}

        self.latest = pkt
        gear_val = pkt.get("gear")
        gear_down = (float(gear_val) >= 0.5) if gear_val is not None else None
        self.phase = detect_flight_phase(
            alt_agl_m=float(pkt.get("alt_agl_m") or 0.0),
            ias_ms=float(pkt.get("ias_ms") or 0.0),
            gear_down=gear_down,
            prev_phase=self.phase,
        )

        if self.on_update is not None:
            self.on_update(pkt)

    def set_waypoint(self, index: int) -> int:
        valid = [w["index"] for w in self.waypoints]
        if index == 0 and self.home is not None:
            self.active_waypoint_index = 0
            return 0
        if index in valid:
            self.active_waypoint_index = index
        return self.active_waypoint_index

    def cycle_waypoint(self, delta: int = 1) -> int:
        valid = [w["index"] for w in self.waypoints if not w.get("is_home")]
        if not valid:
            return 0
        if self.active_waypoint_index not in valid:
            self.active_waypoint_index = valid[0] if delta >= 0 else valid[-1]
            return self.active_waypoint_index
        pos = valid.index(self.active_waypoint_index)
        self.active_waypoint_index = valid[(pos + delta) % len(valid)]
        return self.active_waypoint_index

    def status_dict(self) -> dict[str, Any]:
        return {
            "listening": self.listening,
            "receiving": self.receiving,
            "listen_addr": f"{self.host}:{self.port}",
            "packet_count": self.packet_count,
            "bind_error": self.bind_error,
            "phase": self.phase,
        }


# ---------------------------------------------------------------------------
# Snapshot Builder (Unified Live + DCS-BIOS + Demo)
# ---------------------------------------------------------------------------

def build_flight_snapshot(
    mode: str,
    bridge: FlightTelemetryBridge,
    demo_flight: DemoFlightSimulator,
    cockpit_state: dict[str, Any] | None = None,
    live_values: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the state['flight'] dictionary consumed by the frontend Checklist/Map panel."""
    if mode == "live" and bridge.receiving:
        source = "live_export"
        t = dict(bridge.latest)
        phase = bridge.phase
        waypoints = bridge.waypoints or ([bridge.home] if bridge.home else [])
        home_wp = bridge.home or (waypoints[0] if waypoints else None)
        active_idx = bridge.active_waypoint_index
    elif mode == "live":
        # Live mode with DCS-BIOS only (no CockpitPadExport packet yet): infer parked/flying from gear/WOW
        source = "dcs_bios"
        t = {}
        gen_sw = ((cockpit_state or {}).get("generic") or {}).get("switches") or {}
        phase = "flying" if gen_sw.get("landing_gear") == "UP" else "parked"
        waypoints = []
        home_wp = None
        active_idx = 1
    else:
        source = "demo"
        t = demo_flight.telemetry_dict()
        phase = demo_flight.phase
        waypoints = demo_flight.waypoints
        home_wp = waypoints[0] if waypoints else None
        active_idx = demo_flight.active_waypoint_index

    lat = float(t.get("lat") or 0.0)
    lon = float(t.get("lon") or 0.0)
    hdg = float(t.get("hdg_deg") or 0.0) % 360.0
    ias_ms = float(t.get("ias_ms") or 0.0)
    ias_kt = ias_ms * MS_TO_KT
    alt_agl_m = float(t.get("alt_agl_m") or 0.0)

    home_info = None
    if home_wp and (abs(lat) > 0.001 or abs(lon) > 0.001):
        h_dist = haversine_km(lat, lon, home_wp["lat"], home_wp["lon"])
        h_brg = initial_bearing_deg(lat, lon, home_wp["lat"], home_wp["lon"])
        home_info = {
            "name": home_wp["name"],
            "lat": home_wp["lat"],
            "lon": home_wp["lon"],
            "distance_km": round(h_dist, 1),
            "bearing_deg": int(round(h_brg)) % 360,
            "turn": format_turn_instruction(hdg, h_brg, h_dist),
        }

    active_wp_info = None
    non_home = [w for w in waypoints if not w.get("is_home")]
    if active_idx == 0 and home_wp is not None:
        target_wp = home_wp
    else:
        target_wp = next((w for w in non_home if w["index"] == active_idx), non_home[0] if non_home else home_wp)
    if target_wp and (abs(lat) > 0.001 or abs(lon) > 0.001):
        w_dist = haversine_km(lat, lon, target_wp["lat"], target_wp["lon"])
        w_brg = initial_bearing_deg(lat, lon, target_wp["lat"], target_wp["lon"])
        active_wp_info = {
            "index": target_wp["index"],
            "name": target_wp["name"],
            "is_home": bool(target_wp.get("is_home") or target_wp["index"] == 0),
            "lat": target_wp["lat"],
            "lon": target_wp["lon"],
            "distance_km": round(w_dist, 1),
            "bearing_deg": int(round(w_brg)) % 360,
            "eta": format_eta(w_dist, ias_kt),
            "turn": format_turn_instruction(hdg, w_brg, w_dist),
        }

    signals = evaluate_checklist_signals(
        telemetry=t,
        cockpit_state=cockpit_state,
        live_values=live_values,
        phase=phase,
    )

    return {
        "phase": phase,
        "source": source,
        "connected": bool(mode == "live" and bridge.receiving),
        "demo_phase": demo_flight.phase,
        "aircraft": str(t.get("aircraft") or ""),
        "position": {
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "hdg_deg": round(hdg, 1),
            "alt_agl_m": round(alt_agl_m, 1),
            "ias_kt": round(ias_kt, 1),
        },
        "active_waypoint_index": active_wp_info["index"] if active_wp_info else active_idx,
        "home": home_info,
        "active_waypoint": active_wp_info,
        "waypoints": waypoints,
        "signals": signals,
    }
