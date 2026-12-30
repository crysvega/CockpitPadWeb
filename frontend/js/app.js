import { cockpitSound } from "./sound.js";
import { createFA18CUFCPanel } from "./panels/fa18c_ufc.js";
import { createF16CICPPanel } from "./panels/f16c_icp.js";
import { createA10CPanel } from "./panels/a10c.js";
import { createF14BPanel } from "./panels/f14b.js";
import { createAH64DPanel } from "./panels/ah64d.js";
import { createF15EPanel } from "./panels/f15e.js";
import { createAV8BPanel } from "./panels/av8b.js";
import { createM2000CPanel } from "./panels/m2000c.js";
import { createKa50Panel } from "./panels/ka50.js";
import { createFC3Panel } from "./panels/fc3.js";
import { createGenericCockpitPanel } from "./panels/generic_cockpit.js";
import { createRadiosPanel } from "./panels/radios.js";
import { createGenericSwitchesPanel } from "./panels/generic_switches.js";
import { createMissionPanel } from "./panels/mission_panel.js?v=0.4.3-coffee2";
import { createVRKneeboard } from "./panels/vr_kneeboard.js";

const STORAGE_AIRCRAFT = "cockpitpad_selected_aircraft";
const STORAGE_AUTODETECT = "cockpitpad_auto_detect";
const STORAGE_VIEW = "cockpitpad_active_view";
const STORAGE_SCALE = "cockpitpad.uiScale";

const VALID_AIRCRAFT = new Set([
  "fa18c", "f16c", "a10c", "f14b", "ah64d", "f15e", "av8b", "m2000c", "ka50", "fc3", "generic",
]);

class CockpitPadApp {
  constructor() {
    this.ws = null;
    this.mode = "demo";
    this.state = null;
    this.catalog = [];
    this.reconnectTimer = null;

    const params = new URLSearchParams(window.location.search);
    const vrParam = (params.get("vr") || "").toLowerCase();
    this.vrMode = vrParam === "1" || vrParam === "true";
    this.vrInitialView = (params.get("view") || "auto").toLowerCase();
    this.vrInitialTheme = (params.get("theme") || "oled").toLowerCase();
    this.vrKneeboard = null;

    const savedAc = localStorage.getItem(STORAGE_AIRCRAFT);
    this.selectedAircraft = VALID_AIRCRAFT.has(savedAc) ? savedAc : "fa18c";

    const savedAuto = localStorage.getItem(STORAGE_AUTODETECT);
    this.autoDetect = savedAuto === null ? true : savedAuto === "true";
    this.autoMatchedLive = false;
    this.lastDetectedRaw = "";

    const savedView = localStorage.getItem(STORAGE_VIEW);
    this.activeView = ["cockpit", "radios", "generic"].includes(savedView) ? savedView : "cockpit";

    this.wsDot = document.getElementById("ws-dot");
    this.aircraftSelect = document.getElementById("aircraft-select");
    this.autoDetectBadge = document.getElementById("auto-detect-badge");
    this.modeToggle = document.getElementById("mode-toggle");
    this.modeLabel = document.getElementById("mode-label");
    this.dimmerSlider = document.getElementById("dimmer-slider");
    this.dimmerOverlay = document.getElementById("dimmer-overlay");
    this.soundToggle = document.getElementById("sound-toggle");
    this.fullscreenBtn = document.getElementById("fullscreen-btn");

    this.statusWs = document.getElementById("status-ws");
    this.statusDcs = document.getElementById("status-dcs");
    this.statusClients = document.getElementById("status-clients");

    const sendCmd = (panel, control, value = null, heavy = false) => {
      cockpitSound.click(heavy);
      this.send({ type: "command", panel, control, value });
    };

    this.aircraftPanels = {
      fa18c: createFA18CUFCPanel(document.getElementById("ac-fa18c"), sendCmd),
      f16c: createF16CICPPanel(document.getElementById("ac-f16c"), sendCmd),
      a10c: createA10CPanel(document.getElementById("ac-a10c"), sendCmd),
      f14b: createF14BPanel(document.getElementById("ac-f14b"), sendCmd),
      ah64d: createAH64DPanel(document.getElementById("ac-ah64d"), sendCmd),
      f15e: createF15EPanel(document.getElementById("ac-f15e"), sendCmd),
      av8b: createAV8BPanel(document.getElementById("ac-av8b"), sendCmd),
      m2000c: createM2000CPanel(document.getElementById("ac-m2000c"), sendCmd),
      ka50: createKa50Panel(document.getElementById("ac-ka50"), sendCmd),
      fc3: createFC3Panel(document.getElementById("ac-fc3"), sendCmd),
      generic: createGenericCockpitPanel(document.getElementById("ac-generic"), sendCmd),
    };

    this.radiosPanel = createRadiosPanel(document.getElementById("panel-radios"), sendCmd);
    this.genericPanel = createGenericSwitchesPanel(document.getElementById("panel-switches"), sendCmd);
    const sendFlightAction = (action, payload = {}) => {
      this.send({ type: "flight_action", action, ...payload });
    };
    this.missionPanel = createMissionPanel(
      document.getElementById("cockpit-mission-slot"),
      sendFlightAction,
      document.getElementById("cockpit-checklist-dock")
    );

    if (this.vrMode) {
      document.body.classList.add("vr-mode");
      document.title = "CockpitPad VR Kneeboard";
      const vrRoot = document.getElementById("vr-kneeboard-root");
      if (vrRoot) {
        this.vrKneeboard = createVRKneeboard(vrRoot, {
          sendCmd,
          sendFlightAction,
          setMode: (nextMode) => this.send({ type: "set_mode", mode: nextMode }),
          initialView: this.vrInitialView,
          initialTheme: this.vrInitialTheme,
        });
      }
    }

    this.bindUI();
    this.applySelectedAircraft(this.selectedAircraft, false);
    const savedScale = localStorage.getItem(STORAGE_SCALE);
    this.applyUiScale(["compact", "auto", "large"].includes(savedScale) ? savedScale : "auto", false);
    this.applyActiveView(this.activeView);

    this.updateAutoBadgeUI();
    this.connectWS();
  }

  bindUI() {
    this.aircraftSelect.addEventListener("change", () => {
      cockpitSound.click(false);
      this.autoMatchedLive = false;
      this.applySelectedAircraft(this.aircraftSelect.value, true);
      this.updateAutoBadgeUI();
    });

    this.autoDetectBadge.addEventListener("click", () => {
      cockpitSound.click(false);
      this.autoDetect = !this.autoDetect;
      localStorage.setItem(STORAGE_AUTODETECT, String(this.autoDetect));
      if (!this.autoDetect) this.autoMatchedLive = false;
      this.updateAutoBadgeUI();
    });

    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        cockpitSound.click(false);
        this.applyActiveView(btn.dataset.view);
      });
    });

    this.modeToggle.addEventListener("click", () => {
      cockpitSound.click(true);
      const next = this.mode === "demo" ? "live" : "demo";
      this.send({ type: "set_mode", mode: next });
    });

    this.dimmerSlider.addEventListener("input", () => {
      const val = Number(this.dimmerSlider.value);
      const darkness = Math.max(0, Math.min(0.65, (100 - val) / 100));
      this.dimmerOverlay.style.opacity = String(darkness);
    });

    const scaleGroup = document.getElementById("ui-scale-group");
    if (scaleGroup) {
      scaleGroup.addEventListener("pointerdown", (ev) => {
        const btn = ev.target.closest(".scale-btn");
        if (!btn) return;
        ev.preventDefault();
        cockpitSound.click(false);
        this.applyUiScale(btn.dataset.scale, true);
      });
    }

    this.soundToggle.addEventListener("click", () => {
      cockpitSound.enabled = !cockpitSound.enabled;
      this.soundToggle.classList.toggle("active", cockpitSound.enabled);
      if (cockpitSound.enabled) cockpitSound.click(false);
    });

    this.fullscreenBtn.addEventListener("click", () => {
      cockpitSound.click(false);
      if (!document.fullscreenElement) {
        document.documentElement.requestFullscreen?.().catch(() => {});
      } else {
        document.exitFullscreen?.().catch(() => {});
      }
    });
  }

  applySelectedAircraft(acId, persist = true) {
    if (!VALID_AIRCRAFT.has(acId)) acId = "generic";
    this.selectedAircraft = acId;
    this.aircraftSelect.value = acId;
    if (persist) {
      localStorage.setItem(STORAGE_AIRCRAFT, acId);
    }

    document.querySelectorAll(".aircraft-view").forEach((el) => {
      el.classList.toggle("active", el.id === `ac-${acId}`);
    });

    const meta = this.catalog.find((c) => c.id === acId);
    if (meta) {
      this.radiosPanel.setAircraft?.(meta);
      this.genericPanel.setAircraft?.(meta);
      this.missionPanel.setAircraft?.(meta);
      this.vrKneeboard?.setAircraft?.(meta);
    }
    this.renderAll();
  }

  applyUiScale(scale, persist = true) {
    if (!["compact", "auto", "large"].includes(scale)) scale = "auto";
    document.documentElement.dataset.scale = scale;
    if (persist) localStorage.setItem(STORAGE_SCALE, scale);
    document.querySelectorAll("#ui-scale-group .scale-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.scale === scale);
    });
  }

  applyActiveView(view) {
    this.activeView = view;
    localStorage.setItem(STORAGE_VIEW, view);
    document.querySelectorAll(".tab-btn").forEach((b) => {
      const isAct = b.dataset.view === view;
      b.classList.toggle("active", isAct);
      b.setAttribute("aria-selected", isAct ? "true" : "false");
    });
    document.querySelectorAll(".cockpit-panel").forEach((sec) => {
      sec.classList.toggle("active", sec.id === `view-${view}`);
    });
  }

  updateAutoBadgeUI() {
    this.autoDetectBadge.classList.toggle("active", this.autoDetect);
    this.autoDetectBadge.classList.toggle("locked", this.autoDetect && this.autoMatchedLive && this.mode === "live");
    this.autoDetectBadge.textContent = this.autoDetect ? "AUTO" : "MAN";
  }

  connectWS() {
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const url = `${proto}://${window.location.host}/ws`;
    this.setWsStatus("connecting");

    try {
      this.ws = new WebSocket(url);
    } catch {
      this.scheduleReconnect();
      return;
    }

    this.ws.addEventListener("open", () => this.setWsStatus("connected"));
    this.ws.addEventListener("message", (event) => {
      try {
        this.handleMessage(JSON.parse(event.data));
      } catch {
        // ignore malformed frames
      }
    });
    this.ws.addEventListener("close", () => {
      this.setWsStatus("disconnected");
      this.scheduleReconnect();
    });
    this.ws.addEventListener("error", () => this.setWsStatus("disconnected"));
  }

  scheduleReconnect() {
    if (this.reconnectTimer) return;
    this.reconnectTimer = window.setTimeout(() => {
      this.reconnectTimer = null;
      this.connectWS();
    }, 1500);
  }

  send(payload) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload));
    }
  }

  setWsStatus(state) {
    this.vrKneeboard?.setWsStatus?.(state);
    this.wsDot.classList.remove("connected", "disconnected");
    if (state === "connected") {
      this.wsDot.classList.add("connected");
      this.statusWs.textContent = "WS: CONNECTED";
    } else if (state === "disconnected") {
      this.wsDot.classList.add("disconnected");
      this.statusWs.textContent = "WS: RECONNECTING...";
    } else {
      this.statusWs.textContent = "WS: CONNECTING...";
    }
  }

  handleMessage(msg) {
    if (msg.mode) this.updateModeUI(msg.mode);
    if (msg.status) {
      if (Array.isArray(msg.status.aircraft_catalog) && msg.status.aircraft_catalog.length) {
        this.catalog = msg.status.aircraft_catalog;
        const meta = this.catalog.find((c) => c.id === this.selectedAircraft);
        if (meta) {
          this.radiosPanel.setAircraft?.(meta);
          this.genericPanel.setAircraft?.(meta);
          this.missionPanel.setAircraft?.(meta);
          this.vrKneeboard?.setAircraft?.(meta);
        }
      }
      this.updateStatusBar(msg.status);
      this.vrKneeboard?.setStatus?.(msg.status);
      this.maybeAutoSwitchAircraft(msg.status.detected_aircraft, msg.status.detected_aircraft_id);
    }
    if (msg.detected_aircraft_id) {
      this.maybeAutoSwitchAircraft(msg.detected_aircraft, msg.detected_aircraft_id);
    }
    if (msg.state) {
      this.state = msg.state;
      this.renderAll();
    }
  }

  maybeAutoSwitchAircraft(rawName, resolvedId) {
    if (rawName) {
      this.lastDetectedRaw = rawName;
      this.aircraftPanels.generic.setRawAircraftName?.(rawName);
    }
    if (this.mode === "live" && this.autoDetect && resolvedId && VALID_AIRCRAFT.has(resolvedId)) {
      if (this.selectedAircraft !== resolvedId) {
        this.applySelectedAircraft(resolvedId, false);
      }
      this.autoMatchedLive = true;
      this.updateAutoBadgeUI();
    }
  }

  updateModeUI(mode) {
    this.mode = mode;
    this.modeToggle.classList.toggle("mode-demo", mode === "demo");
    this.modeToggle.classList.toggle("mode-live", mode === "live");
    this.modeLabel.textContent = mode === "demo" ? "DEMO SIM" : "LIVE DCS-BIOS";
    this.missionPanel.setMode?.(mode);
    this.vrKneeboard?.setMode?.(mode);
    this.updateAutoBadgeUI();
  }

  updateStatusBar(status) {
    this.statusClients.textContent = `CLIENTS: ${status.connected_clients ?? 1}`;
    const bios = status.dcs_bios || {};
    const rawAc = status.detected_aircraft || bios.active_aircraft || "";
    if (bios.receiving) {
      const ac = rawAc ? ` (${rawAc})` : "";
      this.statusDcs.textContent = `DCS-BIOS: LIVE STREAM${ac} [${bios.packet_count} pkts]`;
    } else if (bios.listening) {
      this.statusDcs.textContent = `DCS-BIOS: LISTENING ${bios.multicast}${rawAc ? ` (${rawAc})` : ""}`;
    } else {
      this.statusDcs.textContent = "DCS-BIOS: STANDBY (DEMO READY)";
    }
  }

  renderAll() {
    if (!this.state) return;
    if (this.vrMode && this.vrKneeboard) {
      this.vrKneeboard.render(this.state);
      return;
    }
    for (const [id, panel] of Object.entries(this.aircraftPanels)) {
      if (id === "generic") {
        panel.render(this.state);
      } else if (this.state[id]) {
        panel.render(this.state[id], this.state.generic);
      }
    }
    if (this.state.radios) this.radiosPanel.render(this.state.radios);
    if (this.state.generic) this.genericPanel.render(this.state.generic);
    if (this.state.flight) this.missionPanel.render(this.state.flight);
  }
}

window.addEventListener("DOMContentLoaded", () => {
  new CockpitPadApp();
});
