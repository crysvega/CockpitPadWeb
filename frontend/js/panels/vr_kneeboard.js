/**
 * CockpitPad Web v0.4.2 — Dedicated VR Kneeboard Mode (/?vr=1) for OpenKneeboard.
 * Optimized for 3:4 portrait kneeboards (768x1024) and micro-OLED VR headsets (pure #000000).
 * Zero innerHTML thrashing on telemetry ticks: builds DOM & SVG nodes once and patches in-place.
 * v0.4.1: native OpenKneeboard Web Dashboard support (SetPreferredPixelSize + experimental
 * PageBasedContent API, OpenKneeboard v1.9+). Every OpenKneeboard call is feature-detected and
 * wrapped in try/catch, so a plain browser or Window Capture behaves exactly as in v0.4.0.
 * v0.4.2: hands-free OpenKneeboard operation — 5 native HOTAS pages (Auto, Checklist,
 * Moving Map (Route), RTB / Way Home, Radios), hands-free footer inside OpenKneeboard,
 * clickable LIVE/DEMO badge in a plain browser, LIVE · DCS / LIVE · WAIT DCS header status,
 * and automatic checklist stage advance driven by live DCS signals and flight phase.
 */

import { cockpitSound } from "../sound.js";
import { STAGE_ORDER, QUICKREF_TABS, getChecklistProfile } from "./checklists_data.js";

const SVG_NS = "http://www.w3.org/2000/svg";
const ZOOM_LEVELS_KM = [15, 30, 60, 120];
const STORAGE_CHECKED = "cockpitpad_checklist_checked_v1";
const VIEW_ORDER = ["auto", "checklist", "map", "rtb", "radios"];
const COLD_START_STAGES = ["power", "engines", "checks", "taxi"];
const AUTO_ADVANCE_HOLD_MS = 1200;

// ---------------- OpenKneeboard Web Dashboard (Page-Based Content API) ----------------
// Source: https://openkneeboard.com/api/web-dashboards/ and
// https://openkneeboard.com/api/web-dashboards/page-based-content/
// Requires OpenKneeboard v1.9+ and experimental feature "PageBasedContent" version 2024073001.
const OKB_PAGE_WIDTH = 768;
const OKB_PAGE_HEIGHT = 1024;
const OKB_PAGE_FEATURE = { name: "PageBasedContent", version: 2024073001 };
// Fixed, project-unique GUIDs (hard-coded as recommended for a fixed set of pages).
const OKB_PAGES = [
  { guid: "ffbd6718-80cf-416a-ad60-bd10995bc72c", view: "auto", name: "Auto (Parked Checklist / Flying Map)" },
  { guid: "6e4c5f4f-3c43-4943-8f63-9d1ce33efff8", view: "checklist", name: "Checklist" },
  { guid: "27fa237b-b1d2-49b3-a360-26bf3e983249", view: "map", name: "Moving Map (Route)" },
  { guid: "9c4e2d1a-5b83-4f0e-a72c-1d8f4b6e3a91", view: "rtb", name: "RTB / Way Home" },
  { guid: "623ab710-97da-460a-ba9b-06fda1537847", view: "radios", name: "Radios" },
];

function normalizeGuid(guid) {
  return String(guid || "").replace(/[{}]/g, "").trim().toLowerCase();
}

function svgEl(tag, attrs = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    el.setAttribute(k, String(v));
  }
  return el;
}

function shortFreq(freq, mode) {
  if (!freq || mode === "OFF") return "---.--";
  const str = String(freq).trim();
  const num = Number(str);
  if (Number.isFinite(num)) return num.toFixed(2);
  return str.slice(0, 6);
}

export function createVRKneeboard(container, { sendCmd, sendFlightAction, setMode: requestMode, initialView = "auto", initialTheme = "oled" }) {
  let aircraftId = "fa18c";
  let aircraftLabel = "F/A-18C HORNET";
  let mode = "demo";
  let lastState = null;
  let lastFlight = null;

  let viewMode = VIEW_ORDER.includes(initialView) ? initialView : "auto";
  let themeMode = initialTheme === "nvg" ? "nvg" : "oled";
  let activeStage = "engines";
  let activeQuickRef = "nav";
  let lastRouteWpIndex = 1;
  let lastStatus = null;
  let prevPhase = null;
  let stagePickedManually = false;
  let autoAdvanceTimer = null;
  let autoAdvanceKey = "";
  let rtbLockSent = false;
  let isOpenKneeboard = false;
  try {
    isOpenKneeboard = Boolean(window.OpenKneeboard);
  } catch {
    isOpenKneeboard = false;
  }
  let zoomIndex = 1; // 30 km span default
  let syncRunning = false;

  const presetSignatures = { comm1: "", comm2: "" };

  // Share manual checklist progress with the standard Mission Panel
  let manualChecks = {};
  try {
    const raw = localStorage.getItem(STORAGE_CHECKED);
    if (raw) manualChecks = JSON.parse(raw) || {};
  } catch {
    manualChecks = {};
  }

  function saveChecks() {
    try {
      localStorage.setItem(STORAGE_CHECKED, JSON.stringify(manualChecks));
    } catch {
      // ignore storage quota errors
    }
  }

  function checkKey(ac, stage, idx) {
    return `${ac}:${stage}:${idx}`;
  }

  function applyTheme(nextTheme) {
    themeMode = nextTheme === "nvg" ? "nvg" : "oled";
    document.body.dataset.vrTheme = themeMode;
    elThemeBtn.classList.toggle("active", themeMode === "nvg");
    elThemeBtn.textContent = themeMode === "nvg" ? "NVG" : "OLED";
  }

  // ---------------- Build Static VR Shell Once ----------------
  container.innerHTML = `
    <div class="vr-shell">
      <header class="vr-header">
        <div class="vr-head-left">
          <span class="vr-ws-dot" id="vr-ws-dot" title="WebSocket Status"></span>
          <span class="vr-ac-name" id="vr-ac-name">F/A-18C HORNET</span>
          <span class="vr-phase-pill phase-parked" id="vr-phase-pill">PARKED</span>
          <span class="vr-mode-badge" id="vr-mode-badge">DEMO</span>
        </div>

        <div class="vr-head-right">
          <div class="vr-comms-mini" id="vr-comms-mini" title="Tap to open Radios view">
            <span class="vr-comm-tag">C1</span><span class="vr-comm-val" id="vr-c1-mini">305.00</span>
            <span class="vr-comm-sep">|</span>
            <span class="vr-comm-tag">C2</span><span class="vr-comm-val" id="vr-c2-mini">127.50</span>
          </div>

          <div class="vr-view-seg" role="group" aria-label="VR Kneeboard View">
            <button class="vr-seg-btn" data-vr-view="auto" type="button">AUTO</button>
            <button class="vr-seg-btn" data-vr-view="checklist" type="button">CL</button>
            <button class="vr-seg-btn" data-vr-view="map" type="button">MAP</button>
            <button class="vr-seg-btn" data-vr-view="rtb" type="button">RTB</button>
            <button class="vr-seg-btn" data-vr-view="radios" type="button">RAD</button>
          </div>

          <button class="vr-pill-btn" id="vr-theme-btn" type="button" title="Toggle OLED Pure Black / NVG Night Green">OLED</button>
          <button class="vr-pill-btn vr-demo-btn" id="vr-demo-phase-btn" type="button" title="Toggle Demo Parked / Flying">FLY</button>
        </div>
      </header>

      <main class="vr-main">
        <!-- CHECKLIST VIEW -->
        <section class="vr-section active" id="vr-sec-checklist" aria-label="VR Interactive Checklist">
          <div class="vr-cl-card">
            <div class="vr-cl-head">
              <div class="vr-cl-heading">
                <h1 class="vr-stage-title" id="vr-stage-title">Cold start: engines</h1>
                <span class="vr-stage-progress" id="vr-stage-progress">0 / 0</span>
              </div>
              <button class="vr-action-btn" id="vr-reset-stage-btn" type="button">Reset</button>
            </div>
            <div class="vr-cl-list" id="vr-cl-list"></div>
          </div>
          <div class="vr-stage-tabs" id="vr-stage-tabs"></div>
        </section>

        <!-- WAYPOINT MOVING MAP VIEW -->
        <section class="vr-section" id="vr-sec-map" aria-label="VR Waypoint Moving Map">
          <div class="vr-nav-strip">
            <div class="vr-nav-card vr-nav-clickable" id="vr-wp-card" role="button" tabindex="0">
              <div class="vr-nav-head">
                <span class="vr-nav-label" id="vr-wp-label">Waypoint 1</span>
                <span class="vr-dest-badge" id="vr-wp-badge">ACTIVE</span>
              </div>
              <span class="vr-nav-dist" id="vr-wp-dist">--</span>
              <span class="vr-nav-turn" id="vr-wp-turn">--</span>
            </div>

            <div class="vr-nav-card vr-nav-home vr-nav-clickable" id="vr-home-card" role="button" tabindex="0">
              <div class="vr-nav-head">
                <span class="vr-nav-label" id="vr-home-label">Way home</span>
                <span class="vr-dest-badge" id="vr-home-badge">TAP FOR RTB</span>
              </div>
              <span class="vr-nav-dist" id="vr-home-dist">--</span>
              <span class="vr-nav-turn" id="vr-home-turn">--</span>
            </div>
          </div>

          <div class="vr-map-wrap">
            <svg class="vr-map-svg" id="vr-map-svg" viewBox="0 0 640 420" preserveAspectRatio="xMidYMid meet"></svg>
            <div class="vr-map-controls">
              <button class="vr-map-btn" id="vr-wp-prev" type="button" title="Previous Waypoint (PgUp)">&#9664;</button>
              <span class="vr-map-wp-tag">WP</span>
              <button class="vr-map-btn" id="vr-wp-next" type="button" title="Next Waypoint (PgDn)">&#9654;</button>
              <button class="vr-map-btn" id="vr-zoom-out" type="button" title="Zoom Out">&minus;</button>
              <button class="vr-map-btn" id="vr-zoom-in" type="button" title="Zoom In">+</button>
            </div>
            <div class="vr-map-empty" id="vr-map-empty" hidden>
              Waiting for DCS flight export position...
            </div>
          </div>

          <div class="vr-qr-card">
            <div class="vr-qr-head">
              <span class="vr-qr-title" id="vr-qr-title">Navigation</span>
              <div class="vr-qr-tabs" id="vr-qr-tabs"></div>
            </div>
            <div class="vr-qr-grid" id="vr-qr-grid"></div>
          </div>
        </section>

        <!-- RADIOS QUICK VIEW -->
        <section class="vr-section" id="vr-sec-radios" aria-label="VR Radios Quick View">
          <div class="vr-radios-toolbar">
            <span class="vr-radios-heading">MISSION RADIOS — COMM 1 &amp; COMM 2</span>
            <div class="vr-radios-tools-right">
              <span class="vr-sync-status" id="vr-sync-status"></span>
              <button class="vr-action-btn" id="vr-sync-btn" type="button">SYNC PRESETS</button>
            </div>
          </div>

          <div class="vr-radios-grid">
            <div class="vr-radio-card" id="vr-unit-comm1">
              <div class="vr-radio-top">
                <div>
                  <div class="vr-radio-title" id="vr-comm1-title">COMM 1 <span class="vr-radio-band">(UHF)</span></div>
                  <div class="vr-radio-ch" id="vr-comm1-label">CH 1 — TOWER</div>
                </div>
                <div class="vr-radio-badges">
                  <span class="vr-rbadge" id="vr-comm1-rx">RX</span>
                  <span class="vr-rbadge" id="vr-comm1-tx">TX</span>
                  <span class="vr-rbadge" id="vr-comm1-mode">TR+G</span>
                </div>
              </div>
              <div class="vr-freq-row">
                <div class="vr-freq-box vr-freq-active">
                  <span class="vr-freq-lbl">ACTIVE</span>
                  <span class="vr-freq-num" id="vr-comm1-active">305.000</span>
                </div>
                <button class="vr-swap-btn" data-vr-radio="COMM1_SWAP" type="button" title="Swap Active / Standby">&harr;<br /><span>SWAP</span></button>
                <div class="vr-freq-box vr-freq-stby">
                  <span class="vr-freq-lbl">STBY</span>
                  <span class="vr-freq-num" id="vr-comm1-standby">270.100</span>
                </div>
              </div>
              <div class="vr-preset-step-row">
                <button class="vr-step-btn" data-vr-radio="COMM1_PRESET_DEC" type="button">&minus; CH</button>
                <button class="vr-step-btn" data-vr-radio="COMM1_PRESET_INC" type="button">+ CH</button>
              </div>
              <div class="vr-preset-list" id="vr-comm1-presets"></div>
            </div>

            <div class="vr-radio-card" id="vr-unit-comm2">
              <div class="vr-radio-top">
                <div>
                  <div class="vr-radio-title" id="vr-comm2-title">COMM 2 <span class="vr-radio-band">(VHF)</span></div>
                  <div class="vr-radio-ch" id="vr-comm2-label">CH 1 — TOWER</div>
                </div>
                <div class="vr-radio-badges">
                  <span class="vr-rbadge" id="vr-comm2-rx">RX</span>
                  <span class="vr-rbadge" id="vr-comm2-tx">TX</span>
                  <span class="vr-rbadge" id="vr-comm2-mode">TR+G</span>
                </div>
              </div>
              <div class="vr-freq-row">
                <div class="vr-freq-box vr-freq-active">
                  <span class="vr-freq-lbl">ACTIVE</span>
                  <span class="vr-freq-num" id="vr-comm2-active">127.500</span>
                </div>
                <button class="vr-swap-btn" data-vr-radio="COMM2_SWAP" type="button" title="Swap Active / Standby">&harr;<br /><span>SWAP</span></button>
                <div class="vr-freq-box vr-freq-stby">
                  <span class="vr-freq-lbl">STBY</span>
                  <span class="vr-freq-num" id="vr-comm2-standby">121.500</span>
                </div>
              </div>
              <div class="vr-preset-step-row">
                <button class="vr-step-btn" data-vr-radio="COMM2_PRESET_DEC" type="button">&minus; CH</button>
                <button class="vr-step-btn" data-vr-radio="COMM2_PRESET_INC" type="button">+ CH</button>
              </div>
              <div class="vr-preset-list" id="vr-comm2-presets"></div>
            </div>
          </div>
        </section>
      </main>

      <footer class="vr-footer" id="vr-footer">
        Space: Check &middot; PgUp/PgDn: Stage/WP &middot; H: RTB Home &middot; V: View &middot; N: NVG &middot; R: Reset
      </footer>
    </div>
  `;

  // ---------------- Cache DOM References ----------------
  const elWsDot = container.querySelector("#vr-ws-dot");
  const elAcName = container.querySelector("#vr-ac-name");
  const elPhasePill = container.querySelector("#vr-phase-pill");
  const elModeBadge = container.querySelector("#vr-mode-badge");
  const elC1Mini = container.querySelector("#vr-c1-mini");
  const elC2Mini = container.querySelector("#vr-c2-mini");
  const elThemeBtn = container.querySelector("#vr-theme-btn");
  const elDemoBtn = container.querySelector("#vr-demo-phase-btn");
  const elViewBtns = container.querySelectorAll(".vr-seg-btn");

  const elSecChecklist = container.querySelector("#vr-sec-checklist");
  const elSecMap = container.querySelector("#vr-sec-map");
  const elSecRadios = container.querySelector("#vr-sec-radios");

  const elStageTitle = container.querySelector("#vr-stage-title");
  const elStageProgress = container.querySelector("#vr-stage-progress");
  const elClList = container.querySelector("#vr-cl-list");
  const elStageTabs = container.querySelector("#vr-stage-tabs");

  const elWpCard = container.querySelector("#vr-wp-card");
  const elHomeCard = container.querySelector("#vr-home-card");
  const elWpBadge = container.querySelector("#vr-wp-badge");
  const elHomeBadge = container.querySelector("#vr-home-badge");
  const elWpLabel = container.querySelector("#vr-wp-label");
  const elWpDist = container.querySelector("#vr-wp-dist");
  const elWpTurn = container.querySelector("#vr-wp-turn");
  const elHomeLabel = container.querySelector("#vr-home-label");
  const elHomeDist = container.querySelector("#vr-home-dist");
  const elHomeTurn = container.querySelector("#vr-home-turn");
  const elMapSvg = container.querySelector("#vr-map-svg");
  const elMapEmpty = container.querySelector("#vr-map-empty");

  const elQrTitle = container.querySelector("#vr-qr-title");
  const elQrGrid = container.querySelector("#vr-qr-grid");
  const elQrTabs = container.querySelector("#vr-qr-tabs");

  const elSyncBtn = container.querySelector("#vr-sync-btn");
  const elSyncStatus = container.querySelector("#vr-sync-status");
  const elFooter = container.querySelector("#vr-footer");

  if (isOpenKneeboard) {
    document.body.classList.add("vr-okb");
  } else {
    elModeBadge.classList.add("is-clickable");
    elModeBadge.setAttribute("role", "button");
    elModeBadge.title = "Click to switch DEMO / LIVE";
  }

  function currentPageNumber() {
    const idx = VIEW_ORDER.indexOf(viewMode);
    return idx >= 0 ? idx + 1 : 1;
  }

  function updateFooter() {
    if (!elFooter) return;
    if (isOpenKneeboard) {
      elFooter.textContent = `PAGE ${currentPageNumber()}/${VIEW_ORDER.length} · HOTAS: NEXT / PREV PAGE · AUTO-LIVE DCS`;
    }
  }

  // ---------------- Build Persistent SVG Layers (640x420, center 320,210) ----------------
  const MAP_CX = 320;
  const MAP_CY = 210;

  const gGrid = svgEl("g", { class: "vr-map-grid" });
  for (let x = 80; x < 640; x += 80) {
    gGrid.appendChild(svgEl("line", { x1: x, y1: 0, x2: x, y2: 420 }));
  }
  for (let y = 70; y < 420; y += 70) {
    gGrid.appendChild(svgEl("line", { x1: 0, y1: y, x2: 640, y2: y }));
  }
  elMapSvg.appendChild(gGrid);

  const rangeRing = svgEl("circle", { cx: MAP_CX, cy: MAP_CY, r: 120, class: "vr-map-ring" });
  elMapSvg.appendChild(rangeRing);

  const rangeLabel = svgEl("text", { x: MAP_CX + 8, y: MAP_CY - 124, class: "vr-map-ring-label" });
  rangeLabel.textContent = "10 km";
  elMapSvg.appendChild(rangeLabel);

  const northArrow = svgEl("text", { x: MAP_CX, y: 24, "text-anchor": "middle", class: "vr-map-north" });
  northArrow.textContent = "N";
  elMapSvg.appendChild(northArrow);

  const routeLine = svgEl("polyline", { class: "vr-map-route", points: "" });
  elMapSvg.appendChild(routeLine);

  const bearingLine = svgEl("line", { x1: MAP_CX, y1: MAP_CY, x2: MAP_CX, y2: MAP_CY, class: "vr-map-bearing" });
  elMapSvg.appendChild(bearingLine);

  const gWaypoints = svgEl("g", { class: "vr-map-waypoints" });
  elMapSvg.appendChild(gWaypoints);

  const gAircraft = svgEl("g", { class: "vr-map-aircraft", transform: `translate(${MAP_CX} ${MAP_CY}) rotate(0)` });
  gAircraft.appendChild(svgEl("path", { d: "M 0 -17 L 4 -4 L 17 4 L 17 8 L 4 5 L 3 14 L 8 17 L 8 20 L 0 18 L -8 20 L -8 17 L -3 14 L -4 5 L -17 8 L -17 4 L -4 -4 Z" }));
  elMapSvg.appendChild(gAircraft);

  const scaleBar = svgEl("path", { class: "vr-map-scale-bar", d: "M 18 394 L 18 402 L 138 402 L 138 394" });
  elMapSvg.appendChild(scaleBar);
  const scaleText = svgEl("text", { x: 18, y: 388, class: "vr-map-scale-text" });
  scaleText.textContent = "10 km";
  elMapSvg.appendChild(scaleText);

  let wpNodeCache = [];
  let clRowCache = [];

  // Build stage tabs
  for (const st of STAGE_ORDER) {
    const btn = document.createElement("button");
    btn.className = "vr-tab-pill";
    btn.type = "button";
    btn.dataset.stage = st.id;
    btn.textContent = st.short;
    elStageTabs.appendChild(btn);
  }

  // Build quickref tabs
  for (const qt of QUICKREF_TABS) {
    const btn = document.createElement("button");
    btn.className = "vr-tab-pill";
    btn.type = "button";
    btn.dataset.qr = qt.id;
    btn.textContent = qt.label;
    elQrTabs.appendChild(btn);
  }

  // ---------------- View Resolution ----------------
  function getEffectiveView() {
    if (viewMode === "auto") {
      return lastFlight?.phase === "flying" ? "map" : "checklist";
    }
    if (viewMode === "rtb") return "map";
    return viewMode;
  }

  function updateLayoutVisibility() {
    const eff = getEffectiveView();
    elSecChecklist.classList.toggle("active", eff === "checklist");
    elSecMap.classList.toggle("active", eff === "map");
    elSecRadios.classList.toggle("active", eff === "radios");
    elViewBtns.forEach((b) => b.classList.toggle("active", b.dataset.vrView === viewMode));
    elSecMap.classList.toggle("rtb-locked", viewMode === "rtb");
    updateFooter();
  }

  // ---------------- Checklist Helpers ----------------
  function rebuildChecklistRows() {
    const profile = getChecklistProfile(aircraftId);
    const steps = (profile.stages && profile.stages[activeStage]) || [];
    const meta = STAGE_ORDER.find((s) => s.id === activeStage);
    elStageTitle.textContent = meta ? meta.label : activeStage;

    elStageTabs.querySelectorAll(".vr-tab-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.stage === activeStage);
    });

    elClList.innerHTML = "";
    clRowCache = steps.map((step, idx) => {
      const row = document.createElement("div");
      row.className = "vr-cl-row";
      row.dataset.idx = String(idx);

      const badge = document.createElement("span");
      badge.className = "vr-cl-badge";
      badge.textContent = String(idx + 1);

      const body = document.createElement("div");
      body.className = "vr-cl-body";

      const title = document.createElement("div");
      title.className = "vr-cl-title";
      title.textContent = step.title;
      body.appendChild(title);

      if (step.hint) {
        const hint = document.createElement("div");
        hint.className = "vr-cl-hint";
        hint.textContent = step.hint;
        body.appendChild(hint);
      }

      const action = document.createElement("span");
      action.className = "vr-cl-action";
      action.textContent = step.action || "";

      row.appendChild(badge);
      row.appendChild(body);
      row.appendChild(action);
      elClList.appendChild(row);
      return { row, badge, step };
    });
  }

  function updateChecklistStates() {
    const signals = lastFlight?.signals || {};
    let doneCount = 0;
    let firstPendingFound = false;

    clRowCache.forEach(({ row, badge, step }, idx) => {
      const key = checkKey(aircraftId, activeStage, idx);
      let isDone = false;
      if (key in manualChecks) {
        isDone = Boolean(manualChecks[key]);
      } else if (step.signal && signals[step.signal]) {
        isDone = true;
      }

      const isActive = !isDone && !firstPendingFound;
      if (isActive) firstPendingFound = true;
      if (isDone) doneCount += 1;

      row.classList.toggle("is-done", isDone);
      row.classList.toggle("is-active", isActive);
      badge.textContent = isDone ? "✓" : String(idx + 1);
    });

    elStageProgress.textContent = `${doneCount} / ${clRowCache.length}`;
  }

  function checkActiveChecklistStep() {
    const activeItem = clRowCache.find((item) => item.row.classList.contains("is-active"));
    if (!activeItem) return;
    const idx = Number(activeItem.row.dataset.idx);
    manualChecks[checkKey(aircraftId, activeStage, idx)] = true;
    saveChecks();
    cockpitSound.click(false);
    updateChecklistStates();
    // Scroll newly active step into view smoothly
    const nextActive = clRowCache.find((item) => item.row.classList.contains("is-active"));
    if (nextActive) {
      nextActive.row.scrollIntoView({ block: "nearest" });
    }
  }

  function stepChecklistStage(delta) {
    const curIdx = STAGE_ORDER.findIndex((s) => s.id === activeStage);
    const nextIdx = (curIdx + delta + STAGE_ORDER.length) % STAGE_ORDER.length;
    setActiveStage(STAGE_ORDER[nextIdx].id, true);
    cockpitSound.click(false);
  }

  function setActiveStage(stageId, manual) {
    cancelAutoAdvance();
    activeStage = stageId;
    if (manual) stagePickedManually = true;
    rebuildChecklistRows();
    updateChecklistStates();
  }

  function resetCurrentStage() {
    cancelAutoAdvance();
    stagePickedManually = false;
    clRowCache.forEach((_, idx) => {
      delete manualChecks[checkKey(aircraftId, activeStage, idx)];
    });
    saveChecks();
    cockpitSound.click(true);
    updateChecklistStates();
  }

  function toggleHomeRTB() {
    const awp = lastFlight?.active_waypoint;
    const isHome = Boolean(awp && (awp.is_home || awp.index === 0));
    cockpitSound.click(true);
    if (isHome) {
      const validRoute = (lastFlight?.waypoints || [])
        .filter((w) => !w.is_home && w.index > 0)
        .map((w) => w.index);
      const targetIdx = validRoute.includes(lastRouteWpIndex)
        ? lastRouteWpIndex
        : (validRoute[0] ?? 1);
      sendFlightAction("set_waypoint", { index: targetIdx });
    } else {
      sendFlightAction("set_waypoint", { index: 0 });
    }
  }

  // ---------------- Hands-Free Checklist Auto-Advance ----------------
  function cancelAutoAdvance() {
    if (autoAdvanceTimer !== null) {
      clearTimeout(autoAdvanceTimer);
      autoAdvanceTimer = null;
    }
    autoAdvanceKey = "";
  }

  function liveSignalsAvailable() {
    if (mode !== "live" || !lastFlight) return false;
    const signals = lastFlight.signals;
    if (!signals || typeof signals !== "object") return false;
    // Only trust signals that come from real DCS data (export telemetry or DCS-BIOS).
    return lastFlight.source === "live_export" || lastFlight.source === "dcs_bios";
  }

  function stepIsDone(step, idx, stageId, signals) {
    const key = checkKey(aircraftId, stageId, idx);
    if (key in manualChecks) return Boolean(manualChecks[key]);
    return Boolean(step.signal && signals[step.signal]);
  }

  function currentStageSignalComplete() {
    const profile = getChecklistProfile(aircraftId);
    const steps = (profile.stages && profile.stages[activeStage]) || [];
    const signals = lastFlight?.signals || {};
    let signalSteps = 0;
    for (let idx = 0; idx < steps.length; idx += 1) {
      const step = steps[idx];
      if (!step.signal) continue;
      signalSteps += 1;
      if (!stepIsDone(step, idx, activeStage, signals)) return false;
    }
    return signalSteps > 0;
  }

  function evaluateAutoAdvance() {
    if (!liveSignalsAvailable() || stagePickedManually) {
      cancelAutoAdvance();
      return;
    }
    const curIdx = STAGE_ORDER.findIndex((st) => st.id === activeStage);
    if (curIdx < 0 || curIdx >= STAGE_ORDER.length - 1 || !currentStageSignalComplete()) {
      cancelAutoAdvance();
      return;
    }
    const key = `${aircraftId}:${activeStage}`;
    if (autoAdvanceTimer !== null && autoAdvanceKey === key) return; // hold already running
    cancelAutoAdvance();
    autoAdvanceKey = key;
    autoAdvanceTimer = setTimeout(() => {
      autoAdvanceTimer = null;
      autoAdvanceKey = "";
      // Re-check everything after the visual hold: the pilot may have changed stage,
      // aircraft, mode, or a signal may have dropped.
      if (stagePickedManually || !liveSignalsAvailable()) return;
      if (`${aircraftId}:${activeStage}` !== key || !currentStageSignalComplete()) return;
      const idx = STAGE_ORDER.findIndex((st) => st.id === activeStage);
      if (idx < 0 || idx >= STAGE_ORDER.length - 1) return;
      activeStage = STAGE_ORDER[idx + 1].id;
      rebuildChecklistRows();
      updateChecklistStates();
      evaluateAutoAdvance();
    }, AUTO_ADVANCE_HOLD_MS);
  }

  function handlePhaseTransition(phase) {
    if (prevPhase === null) {
      prevPhase = phase;
      return;
    }
    if (phase === prevPhase) return;
    const from = prevPhase;
    prevPhase = phase;
    if (from === "parked" && phase === "flying") {
      if (COLD_START_STAGES.includes(activeStage)) {
        stagePickedManually = false;
        setActiveStage("nav", false); // airborne: leave cold-start stages for the climb/navigation stage
      }
    } else if (from === "flying" && phase === "parked") {
      stagePickedManually = false;
      setActiveStage("shutdown", false);
    }
  }

  // ---------------- Quick Reference ----------------
  function renderQuickRef() {
    const profile = getChecklistProfile(aircraftId);
    const items = (profile.quickref && profile.quickref[activeQuickRef]) || [];
    const meta = QUICKREF_TABS.find((t) => t.id === activeQuickRef);
    elQrTitle.textContent = meta ? meta.label : activeQuickRef;

    elQrTabs.querySelectorAll(".vr-tab-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.qr === activeQuickRef);
    });

    elQrGrid.innerHTML = "";
    for (const item of items) {
      const cell = document.createElement("div");
      cell.className = "vr-qr-row";
      const lbl = document.createElement("span");
      lbl.className = "vr-qr-lbl";
      lbl.textContent = item.label;
      const key = document.createElement("span");
      key.className = "vr-qr-key";
      key.textContent = item.key;
      cell.appendChild(lbl);
      cell.appendChild(key);
      elQrGrid.appendChild(cell);
    }
  }

  // ---------------- Moving Map Update ----------------
  function formatTurnText(turn) {
    if (!turn) return "--";
    if (turn.direction === "left") return `◀ ${turn.text}`;
    if (turn.direction === "right") return `${turn.text} ▶`;
    if (turn.direction === "ahead") return `▲ ${turn.text}`;
    return turn.text;
  }

  function updateMap(flight) {
    const pos = flight.position || {};
    const lat = Number(pos.lat || 0);
    const lon = Number(pos.lon || 0);
    const hdg = Number(pos.hdg_deg || 0);
    const wps = Array.isArray(flight.waypoints) ? flight.waypoints : [];
    const hasPos = Math.abs(lat) > 0.001 || Math.abs(lon) > 0.001;

    elMapEmpty.hidden = hasPos;

    const awp = flight.active_waypoint;
    const homeActive = Boolean(awp && (awp.is_home || awp.index === 0));
    if (awp && !homeActive) {
      lastRouteWpIndex = awp.index;
    }

    elWpCard.classList.toggle("is-active-dest", Boolean(awp) && !homeActive);
    elHomeCard.classList.toggle("is-active-dest", homeActive);
    if (viewMode === "rtb") {
      elWpBadge.textContent = "ROUTE";
      elHomeBadge.textContent = "RTB ACTIVE";
    } else if (isOpenKneeboard) {
      elWpBadge.textContent = homeActive ? "ROUTE PAUSED" : "ACTIVE";
      elHomeBadge.textContent = homeActive ? "RTB ACTIVE" : "WAY HOME";
    } else {
      elWpBadge.textContent = homeActive ? "TAP FOR ROUTE" : "ACTIVE";
      elHomeBadge.textContent = homeActive ? "RTB ACTIVE" : "TAP FOR RTB";
    }

    if (awp && !homeActive) {
      elWpLabel.textContent = `WAYPOINT ${awp.index}${awp.name ? ` — ${awp.name}` : ""}`;
      const eta = awp.eta ? `, ${awp.eta}` : "";
      elWpDist.textContent = `${awp.distance_km} km at ${String(awp.bearing_deg).padStart(3, "0")}°${eta}`;
      elWpTurn.textContent = formatTurnText(awp.turn);
    } else if (homeActive) {
      elWpLabel.textContent = `ROUTE PAUSED (WP ${lastRouteWpIndex})`;
      if (viewMode === "rtb") {
        elWpDist.textContent = `Route WP ${lastRouteWpIndex} · MAP page resumes`;
        elWpTurn.textContent = "Dest: Home";
      } else if (isOpenKneeboard) {
        elWpDist.textContent = "MAP page resumes route";
        elWpTurn.textContent = "Dest: Home";
      } else {
        elWpDist.textContent = "Tap to resume route";
        elWpTurn.textContent = "Dest: Home (H)";
      }
    } else {
      elWpLabel.textContent = "WAYPOINT";
      elWpDist.textContent = "No route loaded";
      elWpTurn.textContent = "--";
    }

    const home = flight.home;
    if (home) {
      elHomeLabel.textContent = home.name ? `WAY HOME — ${home.name}` : "WAY HOME";
      const hEta = homeActive && awp?.eta ? `, ${awp.eta}` : "";
      elHomeDist.textContent = `${home.distance_km} km at ${String(home.bearing_deg).padStart(3, "0")}°${hEta}`;
      elHomeTurn.textContent = formatTurnText(home.turn);
    } else {
      elHomeLabel.textContent = "WAY HOME";
      elHomeDist.textContent = "--";
      elHomeTurn.textContent = "--";
    }

    const spanKm = ZOOM_LEVELS_KM[zoomIndex] || 30;
    const pxPerKm = 390 / spanKm;
    const ringKm = Math.round(spanKm / 3);
    const ringR = ringKm * pxPerKm;
    rangeRing.setAttribute("r", ringR.toFixed(1));
    rangeLabel.setAttribute("y", (MAP_CY - ringR - 5).toFixed(1));
    rangeLabel.textContent = `${ringKm} km`;
    scaleBar.setAttribute("d", `M 18 394 L 18 402 L ${(18 + ringR).toFixed(1)} 402 L ${(18 + ringR).toFixed(1)} 394`);
    scaleText.textContent = `${ringKm} km`;

    gAircraft.setAttribute("transform", `translate(${MAP_CX} ${MAP_CY}) rotate(${hdg.toFixed(1)})`);

    if (!hasPos || wps.length === 0) {
      routeLine.setAttribute("points", "");
      bearingLine.setAttribute("x2", String(MAP_CX));
      bearingLine.setAttribute("y2", String(MAP_CY));
      if (wpNodeCache.length) {
        gWaypoints.innerHTML = "";
        wpNodeCache = [];
      }
      return;
    }

    const cosLat = Math.max(0.2, Math.cos((lat * Math.PI) / 180));
    const project = (wLat, wLon) => {
      const dxKm = (wLon - lon) * 111.32 * cosLat;
      const dyKm = (wLat - lat) * 111.32;
      return {
        x: MAP_CX + dxKm * pxPerKm,
        y: MAP_CY - dyKm * pxPerKm,
      };
    };

    const pts = wps.map((w) => ({ w, ...project(w.lat, w.lon) }));
    routeLine.setAttribute("points", pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" "));

    const activePt = awp ? pts.find((p) => p.w.index === awp.index) : null;
    if (activePt) {
      bearingLine.setAttribute("x2", activePt.x.toFixed(1));
      bearingLine.setAttribute("y2", activePt.y.toFixed(1));
      bearingLine.style.opacity = "1";
    } else {
      bearingLine.style.opacity = "0";
    }

    if (wpNodeCache.length !== pts.length) {
      gWaypoints.innerHTML = "";
      wpNodeCache = pts.map(() => {
        const g = svgEl("g", { class: "vr-wp-group" });
        const halo = svgEl("circle", { r: 21, class: "vr-wp-halo" });
        const dot = svgEl("circle", { r: 15, class: "vr-wp-dot" });
        const lbl = svgEl("text", { y: 5, "text-anchor": "middle", class: "vr-wp-text" });
        g.appendChild(halo);
        g.appendChild(dot);
        g.appendChild(lbl);
        gWaypoints.appendChild(g);
        return { g, lbl };
      });
    }

    pts.forEach((p, idx) => {
      const node = wpNodeCache[idx];
      node.g.setAttribute("transform", `translate(${p.x.toFixed(1)} ${p.y.toFixed(1)})`);
      node.g.dataset.wpIndex = String(p.w.index);
      const isHome = Boolean(p.w.is_home || p.w.index === 0);
      const isActive = Boolean(awp && awp.index === p.w.index);
      node.g.classList.toggle("is-home", isHome);
      node.g.classList.toggle("is-active", isActive);
      node.lbl.textContent = isHome ? "H" : String(p.w.index);
    });
  }

  // ---------------- Radios Quick View Update ----------------
  function renderRadioUnit(prefix, unit, presets) {
    if (!unit) return;
    const isManual = String(unit.preset).toUpperCase() === "MAN";
    container.querySelector(`#vr-${prefix}-label`).textContent = isManual
      ? `MAN — ${unit.active_freq} MHz`
      : `CH ${unit.preset} — ${unit.preset_label || ""}`;
    container.querySelector(`#vr-${prefix}-active`).textContent = unit.mode === "OFF" ? "---.---" : unit.active_freq;
    container.querySelector(`#vr-${prefix}-standby`).textContent = unit.mode === "OFF" ? "---.---" : unit.standby_freq;
    container.querySelector(`#vr-${prefix}-mode`).textContent = unit.mode || "TR";
    container.querySelector(`#vr-${prefix}-rx`).classList.toggle("is-rx", Boolean(unit.rx) && unit.mode !== "OFF");
    container.querySelector(`#vr-${prefix}-tx`).classList.toggle("is-tx", Boolean(unit.tx) && unit.mode !== "OFF");

    const listEl = container.querySelector(`#vr-${prefix}-presets`);
    if (Array.isArray(presets)) {
      const sig = presets.map((p) => `${p.ch}|${p.freq}|${p.label}`).join(";");
      if (sig !== presetSignatures[prefix]) {
        listEl.innerHTML = "";
        for (const p of presets) {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "vr-preset-item";
          btn.dataset.vrRadioUnit = prefix.toUpperCase();
          btn.dataset.vrPresetCh = String(p.ch);
          btn.innerHTML = `<span class="vr-pr-ch">CH ${String(p.ch).padStart(2, "0")}</span><span class="vr-pr-freq">${p.freq}</span><span class="vr-pr-lbl"></span>`;
          btn.querySelector(".vr-pr-lbl").textContent = p.label || "";
          listEl.appendChild(btn);
        }
        presetSignatures[prefix] = sig;
      }
      const activeCh = isManual ? "" : String(unit.preset);
      listEl.querySelectorAll(".vr-preset-item").forEach((b) => {
        b.classList.toggle("is-selected", b.dataset.vrPresetCh === activeCh);
      });
    }
  }

  function updateRadios(radios) {
    if (!radios) return;
    if (radios.comm1) {
      elC1Mini.textContent = shortFreq(radios.comm1.active_freq, radios.comm1.mode);
      renderRadioUnit("comm1", radios.comm1, radios.presets?.comm1);
    }
    if (radios.comm2) {
      elC2Mini.textContent = shortFreq(radios.comm2.active_freq, radios.comm2.mode);
      renderRadioUnit("comm2", radios.comm2, radios.presets?.comm2);
    }
    const sync = radios.preset_sync || {};
    syncRunning = Boolean(sync.running);
    elSyncBtn.textContent = syncRunning ? "STOP SYNC" : "SYNC PRESETS";
    elSyncBtn.classList.toggle("active", syncRunning);
    elSyncStatus.textContent = sync.message || "";
  }

  // ---------------- Zero-Lag Pointerdown Delegation ----------------
  container.addEventListener("pointerdown", (ev) => {
    if (!isOpenKneeboard && ev.target.closest("#vr-mode-badge")) {
      ev.preventDefault();
      cockpitSound.click(true);
      if (typeof requestMode === "function") requestMode(mode === "live" ? "demo" : "live");
      return;
    }

    const viewBtn = ev.target.closest(".vr-seg-btn");
    if (viewBtn) {
      ev.preventDefault();
      cockpitSound.click(false);
      setViewMode(viewBtn.dataset.vrView);
      return;
    }

    if (ev.target.closest("#vr-comms-mini")) {
      ev.preventDefault();
      cockpitSound.click(false);
      setViewMode(viewMode === "radios" ? "auto" : "radios");
      return;
    }

    if (ev.target.closest("#vr-theme-btn")) {
      ev.preventDefault();
      cockpitSound.click(false);
      applyTheme(themeMode === "oled" ? "nvg" : "oled");
      return;
    }

    if (ev.target.closest("#vr-demo-phase-btn")) {
      ev.preventDefault();
      cockpitSound.click(true);
      const nextPhase = lastFlight?.phase === "flying" ? "parked" : "flying";
      sendFlightAction("set_demo_phase", { phase: nextPhase });
      return;
    }

    const stageBtn = ev.target.closest("#vr-stage-tabs .vr-tab-pill");
    if (stageBtn) {
      ev.preventDefault();
      cockpitSound.click(false);
      setActiveStage(stageBtn.dataset.stage, true);
      return;
    }

    const clRow = ev.target.closest(".vr-cl-row");
    if (clRow) {
      ev.preventDefault();
      cockpitSound.click(false);
      const idx = Number(clRow.dataset.idx);
      const key = checkKey(aircraftId, activeStage, idx);
      manualChecks[key] = !clRow.classList.contains("is-done");
      saveChecks();
      updateChecklistStates();
      return;
    }

    if (ev.target.closest("#vr-reset-stage-btn")) {
      ev.preventDefault();
      resetCurrentStage();
      return;
    }

    const qrBtn = ev.target.closest("#vr-qr-tabs .vr-tab-pill");
    if (qrBtn) {
      ev.preventDefault();
      cockpitSound.click(false);
      activeQuickRef = qrBtn.dataset.qr;
      renderQuickRef();
      return;
    }

    if (ev.target.closest("#vr-home-card")) {
      ev.preventDefault();
      cockpitSound.click(true);
      sendFlightAction("set_waypoint", { index: 0 });
      return;
    }

    if (ev.target.closest("#vr-wp-card")) {
      ev.preventDefault();
      const awp = lastFlight?.active_waypoint;
      const isHome = Boolean(awp && (awp.is_home || awp.index === 0));
      if (!isHome) return; // Restore last route WP only; do not cycle
      cockpitSound.click(false);
      const validRoute = (lastFlight?.waypoints || [])
        .filter((w) => !w.is_home && w.index > 0)
        .map((w) => w.index);
      const targetIdx = validRoute.includes(lastRouteWpIndex)
        ? lastRouteWpIndex
        : (validRoute[0] ?? 1);
      sendFlightAction("set_waypoint", { index: targetIdx });
      return;
    }

    if (ev.target.closest("#vr-wp-prev")) {
      ev.preventDefault();
      cockpitSound.click(false);
      sendFlightAction("cycle_waypoint", { delta: -1 });
      return;
    }

    if (ev.target.closest("#vr-wp-next")) {
      ev.preventDefault();
      cockpitSound.click(false);
      sendFlightAction("cycle_waypoint", { delta: 1 });
      return;
    }

    if (ev.target.closest("#vr-zoom-in")) {
      ev.preventDefault();
      cockpitSound.click(false);
      zoomIndex = Math.max(0, zoomIndex - 1);
      if (lastFlight) updateMap(lastFlight);
      return;
    }

    if (ev.target.closest("#vr-zoom-out")) {
      ev.preventDefault();
      cockpitSound.click(false);
      zoomIndex = Math.min(ZOOM_LEVELS_KM.length - 1, zoomIndex + 1);
      if (lastFlight) updateMap(lastFlight);
      return;
    }

    const wpNode = ev.target.closest(".vr-wp-group");
    if (wpNode && wpNode.dataset.wpIndex !== undefined && wpNode.dataset.wpIndex !== "") {
      ev.preventDefault();
      cockpitSound.click(false);
      sendFlightAction("set_waypoint", { index: Number(wpNode.dataset.wpIndex) });
      return;
    }

    if (ev.target.closest("#vr-sync-btn")) {
      ev.preventDefault();
      if (syncRunning) sendCmd("radios", "STOP_SYNC", null, false);
      else sendCmd("radios", "SYNC_PRESETS", "both", false);
      return;
    }

    const radioBtn = ev.target.closest("button[data-vr-radio]");
    if (radioBtn) {
      ev.preventDefault();
      sendCmd("radios", radioBtn.dataset.vrRadio, null, false);
      return;
    }

    const presetBtn = ev.target.closest(".vr-preset-item");
    if (presetBtn) {
      ev.preventDefault();
      const ch = Number(presetBtn.dataset.vrPresetCh);
      const unit = presetBtn.dataset.vrRadioUnit;
      if (Number.isFinite(ch) && ch > 0 && unit) {
        sendCmd("radios", `${unit}_PRESET_SELECT`, ch, false);
      }
    }
  });

  // ---------------- Hands-Free Keyboard / HOTAS Shortcuts ----------------
  function onKeyDown(ev) {
    if (ev.ctrlKey || ev.altKey || ev.metaKey) return;
    const tag = (ev.target?.tagName || "").toUpperCase();
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

    const eff = getEffectiveView();
    if (ev.code === "Space" || ev.code === "Enter") {
      if (eff === "checklist") {
        ev.preventDefault();
        checkActiveChecklistStep();
      }
      return;
    }

    if (ev.code === "PageUp" || ev.key === "[") {
      ev.preventDefault();
      if (eff === "checklist") stepChecklistStage(-1);
      else if (eff === "map") {
        cockpitSound.click(false);
        sendFlightAction("cycle_waypoint", { delta: -1 });
      }
      return;
    }

    if (ev.code === "PageDown" || ev.key === "]") {
      ev.preventDefault();
      if (eff === "checklist") stepChecklistStage(1);
      else if (eff === "map") {
        cockpitSound.click(false);
        sendFlightAction("cycle_waypoint", { delta: 1 });
      }
      return;
    }

    if (ev.code === "KeyH") {
      ev.preventDefault();
      toggleHomeRTB();
      return;
    }

    if (ev.code === "KeyV") {
      ev.preventDefault();
      cockpitSound.click(false);
      const idx = VIEW_ORDER.indexOf(viewMode);
      setViewMode(VIEW_ORDER[(idx + 1) % VIEW_ORDER.length]);
      return;
    }

    if (ev.code === "KeyN") {
      ev.preventDefault();
      cockpitSound.click(false);
      applyTheme(themeMode === "oled" ? "nvg" : "oled");
      return;
    }

    if (ev.code === "KeyR") {
      if (eff === "checklist") {
        ev.preventDefault();
        resetCurrentStage();
      }
    }
  }
  window.addEventListener("keydown", onKeyDown);

  // ---------------- View Selection ----------------
  // OpenKneeboard page-based state (stays inert outside an OpenKneeboard Web Dashboard).
  let okbPagesActive = false;
  let okbGuidToView = new Map();
  let okbViewToGuid = new Map();

  function routeWaypointIndices() {
    return (lastFlight?.waypoints || [])
      .filter((w) => !w.is_home && w.index > 0)
      .map((w) => w.index);
  }

  function isHomeActive() {
    const awp = lastFlight?.active_waypoint;
    return Boolean(awp && (awp.is_home || awp.index === 0));
  }

  // Page-specific waypoint behavior:
  //  - RTB / Way Home locks the destination to Home (index 0).
  //  - Moving Map (Route) restores the last route waypoint if Home is currently selected.
  function applyViewWaypointBehavior(view) {
    if (view === "rtb") {
      if (!isHomeActive()) sendFlightAction("set_waypoint", { index: 0 });
    } else if (view === "map") {
      if (isHomeActive()) {
        const validRoute = routeWaypointIndices();
        const targetIdx = validRoute.includes(lastRouteWpIndex) ? lastRouteWpIndex : (validRoute[0] ?? 1);
        sendFlightAction("set_waypoint", { index: targetIdx });
      }
    }
  }

  function setViewMode(next) {
    if (!VIEW_ORDER.includes(next)) return;
    const changed = next !== viewMode;
    viewMode = next;
    updateLayoutVisibility();
    if (changed) applyViewWaypointBehavior(next);
    requestOkbPageForView(next);
  }

  // Ask OpenKneeboard to move its page indicator to the page matching this view.
  // OpenKneeboard may or may not honor the request; the local view already changed,
  // and the authoritative pageChanged event will re-apply the view if honored.
  function requestOkbPageForView(view) {
    if (!okbPagesActive) return;
    const guid = okbViewToGuid.get(view);
    if (!guid) return;
    try {
      const okb = window.OpenKneeboard;
      if (!okb || typeof okb.RequestPageChange !== "function") return;
      const ret = okb.RequestPageChange(guid);
      if (ret && typeof ret.catch === "function") ret.catch(() => {});
    } catch {
      // Older or different experimental API versions: ignore, local view still works.
    }
  }

  function onOkbPageChanged(ev) {
    try {
      const page = ev && ev.detail && ev.detail.page;
      if (!page) return;
      const guid = normalizeGuid(page.guid);
      let view = null;
      const extra = page.extraData;
      if (extra && typeof extra === "object" && VIEW_ORDER.includes(extra.view)) {
        view = extra.view;
      } else if (okbGuidToView.has(guid)) {
        view = okbGuidToView.get(guid);
      } else {
        const known = OKB_PAGES.find((k) => k.guid === guid);
        if (known) view = known.view;
      }
      if (!view) return;
      const changed = view !== viewMode;
      viewMode = view;
      updateLayoutVisibility();
      if (changed) applyViewWaypointBehavior(view);
    } catch {
      // Never let a malformed event break the kneeboard.
    }
  }

  function mapOkbPages(pages) {
    const guidToView = new Map();
    const viewToGuid = new Map();
    const list = Array.isArray(pages) ? pages : [];
    list.forEach((p, i) => {
      const guid = normalizeGuid(p && p.guid);
      if (!guid) return;
      let view = null;
      const extra = p.extraData;
      if (extra && typeof extra === "object" && VIEW_ORDER.includes(extra.view)) {
        view = extra.view;
      } else {
        const known = OKB_PAGES.find((k) => k.guid === guid);
        if (known) view = known.view;
        else if (list.length === OKB_PAGES.length) view = VIEW_ORDER[i];
      }
      if (view && !viewToGuid.has(view)) {
        guidToView.set(guid, view);
        viewToGuid.set(view, guid);
      }
    });
    okbGuidToView = guidToView;
    okbViewToGuid = viewToGuid;
  }

  function onOkbPagesChanged(ev) {
    try {
      const pages = ev && ev.detail && ev.detail.pages;
      if (Array.isArray(pages) && pages.length) mapOkbPages(pages);
    } catch {
      // ignore
    }
  }

  async function initOpenKneeboard() {
    let okb = null;
    try {
      okb = window.OpenKneeboard;
    } catch {
      return;
    }
    if (!okb || typeof okb !== "object") return; // Standard browser / Window Capture

    try {
      document.body.classList.add("OpenKneeboard");
    } catch {
      // ignore
    }

    // Preferred size works on older Web Dashboard builds too (v1.8+).
    try {
      if (typeof okb.SetPreferredPixelSize === "function") {
        const ret = okb.SetPreferredPixelSize(OKB_PAGE_WIDTH, OKB_PAGE_HEIGHT);
        if (ret && typeof ret.catch === "function") await ret.catch(() => {});
      }
    } catch {
      // ignore
    }

    // 1. Enable the experimental PageBasedContent feature (v1.9+).
    try {
      if (typeof okb.EnableExperimentalFeatures === "function") {
        await okb.EnableExperimentalFeatures([OKB_PAGE_FEATURE]);
      } else if (typeof okb.EnableExperimentalFeature === "function") {
        await okb.EnableExperimentalFeature(OKB_PAGE_FEATURE.name, OKB_PAGE_FEATURE.version);
      } else {
        return;
      }
    } catch {
      return; // Feature unavailable: keep header pills + keyboard shortcuts.
    }

    // 2. Subscribe to events before GetPages()/SetPages().
    try {
      okb.addEventListener("pageChanged", onOkbPageChanged);
      okb.addEventListener("pagesChanged", onOkbPagesChanged);
    } catch {
      return;
    }

    // 3. Re-use pages registered by a peer view, otherwise register our 4 fixed pages.
    let pages = null;
    try {
      if (typeof okb.GetPages === "function") {
        const existing = await okb.GetPages();
        if (existing && existing.havePages && Array.isArray(existing.pages) && existing.pages.length) {
          pages = existing.pages;
        }
      }
    } catch {
      pages = null;
    }

    const desiredPages = () =>
      OKB_PAGES.map((p) => ({
        guid: p.guid,
        pixelSize: { width: OKB_PAGE_WIDTH, height: OKB_PAGE_HEIGHT },
        extraData: { view: p.view, name: p.name },
      }));

    if (pages) {
      // A peer view (e.g. an older v0.4.1 tab) may have registered the previous 4-page set.
      const knownGuids = new Set(OKB_PAGES.map((p) => p.guid));
      const existingGuids = new Set(pages.map((p) => normalizeGuid(p && p.guid)));
      const ours = [...existingGuids].every((g) => knownGuids.has(g));
      const missing = OKB_PAGES.some((p) => !existingGuids.has(p.guid));
      if (ours && missing) {
        try {
          if (typeof okb.SetPages === "function") {
            const desired = desiredPages();
            await okb.SetPages(desired);
            pages = desired;
          }
        } catch {
          // keep existing pages
        }
      }
    }

    if (!pages) {
      const desired = OKB_PAGES.map((p) => ({
        guid: p.guid,
        pixelSize: { width: OKB_PAGE_WIDTH, height: OKB_PAGE_HEIGHT },
        extraData: { view: p.view, name: p.name },
      }));
      try {
        if (typeof okb.SetPages !== "function") return;
        await okb.SetPages(desired);
        pages = desired;
      } catch {
        return;
      }
    }

    mapOkbPages(pages);
    okbPagesActive = okbViewToGuid.size > 0;

    // If the URL asked for a specific startup view (e.g. &view=radios), request that page.
    if (okbPagesActive && viewMode !== "auto") {
      requestOkbPageForView(viewMode);
    }
  }

  function dcsTelemetryActive() {
    if (lastStatus && typeof lastStatus.dcs_live === "boolean") return lastStatus.dcs_live;
    if (lastFlight && typeof lastFlight.connected === "boolean" && lastFlight.connected) return true;
    if (lastStatus?.flight_export?.receiving) return true;
    if (lastStatus?.dcs_bios?.receiving) return true;
    return Boolean(lastFlight && lastFlight.source === "live_export");
  }

  function updateModeBadge() {
    elModeBadge.classList.remove("is-live", "is-waiting");
    if (mode !== "live") {
      elModeBadge.textContent = "DEMO";
      return;
    }
    if (dcsTelemetryActive()) {
      elModeBadge.textContent = "LIVE · DCS";
      elModeBadge.classList.add("is-live");
    } else {
      elModeBadge.textContent = "LIVE · WAIT DCS";
      elModeBadge.classList.add("is-waiting");
    }
  }

  // ---------------- Initial Render ----------------
  applyTheme(themeMode);
  updateModeBadge();
  updateFooter();
  rebuildChecklistRows();
  renderQuickRef();
  updateLayoutVisibility();
  initOpenKneeboard();

  return {
    setWsStatus(status) {
      elWsDot.classList.remove("connected", "disconnected");
      if (status === "connected") elWsDot.classList.add("connected");
      else if (status === "disconnected") elWsDot.classList.add("disconnected");
    },

    setAircraft(meta) {
      if (!meta || !meta.id) return;
      const changed = meta.id !== aircraftId;
      aircraftId = meta.id;
      aircraftLabel = (meta.name || meta.id).toUpperCase();
      elAcName.textContent = aircraftLabel;
      if (changed) {
        cancelAutoAdvance();
        stagePickedManually = false;
        rebuildChecklistRows();
        renderQuickRef();
        updateChecklistStates();
      }
    },

    setMode(nextMode) {
      mode = nextMode;
      updateModeBadge();
      elDemoBtn.hidden = mode !== "demo";
      if (mode !== "live") cancelAutoAdvance();
    },

    setStatus(status) {
      if (!status) return;
      lastStatus = status;
      updateModeBadge();
    },

    render(state) {
      if (!state) return;
      lastState = state;
      if (state.radios) updateRadios(state.radios);

      const flight = state.flight;
      if (!flight) return;
      lastFlight = flight;

      handlePhaseTransition(flight.phase === "flying" ? "flying" : "parked");
      updateModeBadge();

      const isFlying = flight.phase === "flying";
      elPhasePill.textContent = isFlying ? "FLYING" : "PARKED";
      elPhasePill.classList.toggle("phase-flying", isFlying);
      elPhasePill.classList.toggle("phase-parked", !isFlying);

      elDemoBtn.hidden = mode !== "demo";
      elDemoBtn.textContent = isFlying ? "PARK" : "FLY";

      updateLayoutVisibility();
      updateChecklistStates();
      evaluateAutoAdvance();
      // Startup with &view=rtb (or a page that was selected before telemetry arrived):
      // lock Home once a waypoint is known.
      if (viewMode === "rtb" && flight.active_waypoint && !isHomeActive() && !rtbLockSent) {
        rtbLockSent = true;
        sendFlightAction("set_waypoint", { index: 0 });
      } else if (viewMode === "rtb" && isHomeActive()) {
        rtbLockSent = false;
      }
      updateMap(flight);
    },
  };
}
