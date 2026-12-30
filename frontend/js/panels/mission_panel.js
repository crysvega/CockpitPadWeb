/**
 * Adaptive Mission Panel — Interactive Checklist (Parked) <-> Waypoint Moving Map (Flying).
 * Zero innerHTML thrashing on telemetry ticks: builds DOM & SVG nodes once and patches in-place.
 */

import { cockpitSound } from "../sound.js";
import { STAGE_ORDER, QUICKREF_TABS, getChecklistProfile } from "./checklists_data.js";

const SVG_NS = "http://www.w3.org/2000/svg";
const ZOOM_LEVELS_KM = [15, 30, 60, 120];
const STORAGE_OVERRIDE = "cockpitpad_mission_layout_override";
const STORAGE_CHECKED = "cockpitpad_checklist_checked_v1";

function svgEl(tag, attrs = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    el.setAttribute(k, String(v));
  }
  return el;
}

export function createMissionPanel(container, sendFlightAction, checklistDock = null) {
  const landscapeMQ = window.matchMedia("(min-width: 1024px) and (orientation: landscape)");
  let aircraftId = "fa18c";
  let aircraftLabel = "F/A-18C Hornet";
  let mode = "demo";
  let lastFlight = null;

  let activeStage = "engines";
  let activeQuickRef = "nav";
  let lastRouteWpIndex = 1;
  let zoomIndex = 1; // 30 km span default
  const savedOv = localStorage.getItem(STORAGE_OVERRIDE);
  let layoutOverride = ["auto", "checklist", "map"].includes(savedOv) ? savedOv : "auto";

  // Manual check/uncheck map: key = "ac:stage:idx" -> true (checked) | false (explicitly unchecked)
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

  // ---------------- Build Static Shell Once ----------------
  container.innerHTML = `
    <div class="mission-shell">
      <div class="mission-header">
        <div class="mission-title-group">
          <span class="mission-ac-name" id="mp-ac-name">F/A-18C Hornet</span>
          <span class="mission-phase-pill phase-parked" id="mp-phase-pill">Parked</span>
          <span class="mission-source-pill" id="mp-source-pill">Demo</span>
        </div>

        <div class="mission-controls">
          <div class="mission-seg" role="group" aria-label="View mode">
            <button class="mission-seg-btn" data-ov="auto">Auto</button>
            <button class="mission-seg-btn" data-ov="checklist">Checklist</button>
            <button class="mission-seg-btn" data-ov="map">Map</button>
          </div>
          <button class="mission-demo-toggle" id="mp-demo-phase-btn" title="Switch Demo between Parked (Checklist) and Flying (Waypoint Map)">
            Test: Fly ✈
          </button>
        </div>
      </div>

      <!-- CHECKLIST VIEW (Auto-shown when Parked) -->
      <div class="mission-section active" id="mp-checklist-section">
        <div class="cl-card">
          <div class="cl-card-head">
            <div class="cl-stage-heading">
              <h2 class="cl-stage-title" id="mp-stage-title">Cold start: engines</h2>
              <span class="cl-progress-badge" id="mp-stage-progress">0 / 0 done</span>
            </div>
            <button class="cl-reset-btn" id="mp-reset-stage-btn">Reset stage</button>
          </div>
          <div class="cl-list" id="mp-cl-list"></div>
        </div>
        <div class="cl-stage-tabs" id="mp-stage-tabs"></div>
      </div>

      <!-- MOVING MAP VIEW (Auto-shown when Flying) -->
      <div class="mission-section" id="mp-map-section">
        <div class="map-nav-strip">
          <div class="map-nav-cell map-nav-clickable" id="mp-wp-card" role="button" tabindex="0" title="Tap to select route waypoint">
            <div class="map-nav-head-row">
              <span class="map-nav-label" id="mp-wp-label">Waypoint 1</span>
              <span class="map-dest-badge" id="mp-wp-badge">ACTIVE</span>
            </div>
            <div class="map-nav-main" id="mp-wp-dist">-- km at ---°</div>
            <div class="map-nav-turn" id="mp-wp-turn">--</div>
          </div>
          <div class="map-nav-cell map-nav-clickable" id="mp-home-card" role="button" tabindex="0" title="Tap to set Home as active destination (RTB)">
            <div class="map-nav-head-row">
              <span class="map-nav-label" id="mp-home-label">Way home</span>
              <span class="map-dest-badge" id="mp-home-badge">TAP FOR RTB</span>
            </div>
            <div class="map-nav-main" id="mp-home-dist">-- km at ---°</div>
            <div class="map-nav-turn" id="mp-home-turn">--</div>
          </div>
        </div>

        <div class="map-canvas-wrap">
          <svg id="mp-map-svg" class="map-svg" viewBox="0 0 640 360" preserveAspectRatio="xMidYMid slice" aria-label="Tactical Waypoint Map"></svg>
          <div class="map-overlay-tl">
            <button class="map-ctrl-btn" id="mp-wp-prev" title="Previous Waypoint">◀ WP</button>
            <button class="map-ctrl-btn" id="mp-wp-next" title="Next Waypoint">WP ▶</button>
          </div>
          <div class="map-overlay-tr">
            <button class="map-ctrl-btn" id="mp-zoom-in" title="Zoom In">+</button>
            <button class="map-ctrl-btn" id="mp-zoom-out" title="Zoom Out">−</button>
          </div>
          <div class="map-empty-banner" id="mp-map-empty" hidden>
            Waiting for live position / waypoints from DCS (CockpitPadExport.lua)
          </div>
        </div>

        <div class="qr-card">
          <div class="qr-title" id="mp-qr-title">Navigation &amp; autopilot</div>
          <div class="qr-grid" id="mp-qr-grid"></div>
        </div>
        <div class="cl-stage-tabs" id="mp-qr-tabs"></div>
      </div>
    </div>
  `;

  const elAcName = container.querySelector("#mp-ac-name");
  const elPhasePill = container.querySelector("#mp-phase-pill");
  const elSourcePill = container.querySelector("#mp-source-pill");
  const elDemoBtn = container.querySelector("#mp-demo-phase-btn");
  const elShell = container.querySelector(".mission-shell");
  const elSegGroup = container.querySelector(".mission-seg");
  const elClSection = container.querySelector("#mp-checklist-section");
  const elMapSection = container.querySelector("#mp-map-section");
  const elStageTitle = container.querySelector("#mp-stage-title");
  const elStageProgress = container.querySelector("#mp-stage-progress");
  const elResetBtn = container.querySelector("#mp-reset-stage-btn");
  const elClList = container.querySelector("#mp-cl-list");
  const elStageTabs = container.querySelector("#mp-stage-tabs");
  const elWpCard = container.querySelector("#mp-wp-card");
  const elWpBadge = container.querySelector("#mp-wp-badge");
  const elWpLabel = container.querySelector("#mp-wp-label");
  const elWpDist = container.querySelector("#mp-wp-dist");
  const elWpTurn = container.querySelector("#mp-wp-turn");
  const elHomeCard = container.querySelector("#mp-home-card");
  const elHomeBadge = container.querySelector("#mp-home-badge");
  const elHomeLabel = container.querySelector("#mp-home-label");
  const elHomeDist = container.querySelector("#mp-home-dist");
  const elHomeTurn = container.querySelector("#mp-home-turn");
  const elMapSvg = container.querySelector("#mp-map-svg");
  const elMapEmpty = container.querySelector("#mp-map-empty");
  const elQrTitle = container.querySelector("#mp-qr-title");
  const elQrGrid = container.querySelector("#mp-qr-grid");
  const elQrTabs = container.querySelector("#mp-qr-tabs");

  // ---------------- Build Static Map SVG Layers Once ----------------
  const gGrid = svgEl("g", { class: "map-grid" });
  for (let x = 80; x < 640; x += 80) {
    gGrid.appendChild(svgEl("line", { x1: x, y1: 0, x2: x, y2: 360 }));
  }
  for (let y = 60; y < 360; y += 60) {
    gGrid.appendChild(svgEl("line", { x1: 0, y1: y, x2: 640, y2: y }));
  }
  elMapSvg.appendChild(gGrid);

  const rangeRing = svgEl("circle", { cx: 320, cy: 180, r: 110, class: "map-range-ring" });
  const rangeLabel = svgEl("text", { x: 410, y: 266, class: "map-range-label" });
  rangeLabel.textContent = "10 km";
  elMapSvg.appendChild(rangeRing);
  elMapSvg.appendChild(rangeLabel);

  const routeLine = svgEl("polyline", { points: "", class: "map-route-line" });
  const bearingLine = svgEl("line", { x1: 320, y1: 180, x2: 320, y2: 180, class: "map-bearing-line" });
  const gWaypoints = svgEl("g", { class: "map-waypoints" });
  elMapSvg.appendChild(routeLine);
  elMapSvg.appendChild(bearingLine);
  elMapSvg.appendChild(gWaypoints);

  // Aircraft icon centered at (320, 180)
  const gAircraft = svgEl("g", { transform: "translate(320 180) rotate(0)", class: "map-aircraft" });
  gAircraft.appendChild(
    svgEl("path", {
      d: "M 0 -14 L 3 -5 L 13 3 L 13 6 L 3 2 L 2 9 L 6 12 L 6 14 L 0 12 L -6 14 L -6 12 L -2 9 L -3 2 L -13 6 L -13 3 L -3 -5 Z",
    })
  );
  elMapSvg.appendChild(gAircraft);

  // North indicator & scale bar
  const northText = svgEl("text", { x: 616, y: 24, class: "map-north-label", "text-anchor": "end" });
  northText.textContent = "N";
  elMapSvg.appendChild(northText);

  const scaleBar = svgEl("path", { d: "M 18 336 L 18 342 L 128 342 L 128 336", class: "map-scale-bar" });
  const scaleText = svgEl("text", { x: 20, y: 332, class: "map-scale-text" });
  scaleText.textContent = "10 km";
  elMapSvg.appendChild(scaleBar);
  elMapSvg.appendChild(scaleText);

  // Cache for waypoint SVG nodes so we only recreate if waypoint count changes
  let wpNodeCache = [];
  let clRowCache = [];

  // ---------------- Build Stage & Quick-Ref Tabs ----------------
  for (const st of STAGE_ORDER) {
    const btn = document.createElement("button");
    btn.className = "cl-tab-pill";
    btn.dataset.stage = st.id;
    btn.textContent = st.label;
    elStageTabs.appendChild(btn);
  }

  for (const qt of QUICKREF_TABS) {
    const btn = document.createElement("button");
    btn.className = "cl-tab-pill";
    btn.dataset.qr = qt.id;
    btn.textContent = qt.label;
    elQrTabs.appendChild(btn);
  }

  // ---------------- Zero-Lag Pointerdown Delegation ----------------
  container.addEventListener("pointerdown", (ev) => {
    const ovBtn = ev.target.closest(".mission-seg-btn");
    if (ovBtn) {
      ev.preventDefault();
      cockpitSound.click(false);
      layoutOverride = ovBtn.dataset.ov;
      localStorage.setItem(STORAGE_OVERRIDE, layoutOverride);
      updateLayoutVisibility();
      return;
    }

    if (ev.target.closest("#mp-demo-phase-btn")) {
      ev.preventDefault();
      cockpitSound.click(true);
      const nextPhase = lastFlight?.phase === "flying" ? "parked" : "flying";
      sendFlightAction("set_demo_phase", { phase: nextPhase });
      return;
    }



    const qrBtn = ev.target.closest("#mp-qr-tabs .cl-tab-pill");
    if (qrBtn) {
      ev.preventDefault();
      cockpitSound.click(false);
      activeQuickRef = qrBtn.dataset.qr;
      renderQuickRef();
      return;
    }

    if (ev.target.closest("#mp-home-card")) {
      ev.preventDefault();
      cockpitSound.click(true);
      sendFlightAction("set_waypoint", { index: 0 });
      return;
    }

    if (ev.target.closest("#mp-wp-card")) {
      ev.preventDefault();
      const awp = lastFlight?.active_waypoint;
      const isHome = Boolean(awp && (awp.is_home || awp.index === 0));
      if (!isHome) {
        // Already on a route waypoint: do not cycle (use ◀ WP ▶ or tap a waypoint on the map)
        return;
      }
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

    if (ev.target.closest("#mp-wp-prev")) {
      ev.preventDefault();
      cockpitSound.click(false);
      sendFlightAction("cycle_waypoint", { delta: -1 });
      return;
    }

    if (ev.target.closest("#mp-wp-next")) {
      ev.preventDefault();
      cockpitSound.click(false);
      sendFlightAction("cycle_waypoint", { delta: 1 });
      return;
    }

    if (ev.target.closest("#mp-zoom-in")) {
      ev.preventDefault();
      cockpitSound.click(false);
      zoomIndex = Math.max(0, zoomIndex - 1);
      if (lastFlight) updateMap(lastFlight);
      return;
    }

    if (ev.target.closest("#mp-zoom-out")) {
      ev.preventDefault();
      cockpitSound.click(false);
      zoomIndex = Math.min(ZOOM_LEVELS_KM.length - 1, zoomIndex + 1);
      if (lastFlight) updateMap(lastFlight);
      return;
    }

    const wpNode = ev.target.closest(".map-wp-group");
    if (wpNode && wpNode.dataset.wpIndex !== undefined && wpNode.dataset.wpIndex !== "") {
      ev.preventDefault();
      cockpitSound.click(false);
      sendFlightAction("set_waypoint", { index: Number(wpNode.dataset.wpIndex) });
    }
  });

  // Dedicated pointerdown listener on elClSection so touches work both docked (landscape) and inline (portrait)
  elClSection.addEventListener("pointerdown", (ev) => {
    const stageBtn = ev.target.closest("#mp-stage-tabs .cl-tab-pill");
    if (stageBtn) {
      ev.preventDefault();
      cockpitSound.click(false);
      activeStage = stageBtn.dataset.stage;
      rebuildChecklistRows();
      updateChecklistStates();
      return;
    }

    const rowEl = ev.target.closest(".cl-row");
    if (rowEl) {
      ev.preventDefault();
      cockpitSound.click(false);
      const idx = Number(rowEl.dataset.idx);
      const key = checkKey(aircraftId, activeStage, idx);
      const currentlyDone = rowEl.classList.contains("is-done");
      manualChecks[key] = !currentlyDone;
      saveChecks();
      updateChecklistStates();
      return;
    }

    if (ev.target.closest("#mp-reset-stage-btn")) {
      ev.preventDefault();
      cockpitSound.click(true);
      const prefix = `${aircraftId}:${activeStage}:`;
      for (const k of Object.keys(manualChecks)) {
        if (k.startsWith(prefix)) delete manualChecks[k];
      }
      saveChecks();
      updateChecklistStates();
      return;
    }
  });

  function checkKey(ac, stage, idx) {
    return `${ac}:${stage}:${idx}`;
  }

  // One support link follows the visible checklist or Flying/Map stage bar.
  const coffeeTemplate = document.getElementById("coffee-link-template");
  const coffeeLink = coffeeTemplate ? coffeeTemplate.content.firstElementChild.cloneNode(true) : null;

  function placeCoffeeLink(dualLandscape) {
    if (!coffeeLink) return;
    // Landscape displays both bars; prefer the Flying/Map quick-reference bar.
    const target = dualLandscape || elMapSection.classList.contains("active") ? elQrTabs : elStageTabs;
    if (coffeeLink.parentElement !== target) {
      target.appendChild(coffeeLink);
    }
  }

  function updateLayoutVisibility() {
    container.querySelectorAll(".mission-seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.ov === layoutOverride);
    });

    const dualLandscape = Boolean(checklistDock && landscapeMQ.matches);
    if (elSegGroup) {
      elSegGroup.hidden = dualLandscape;
    }

    if (dualLandscape) {
      if (elClSection.parentElement !== checklistDock) {
        checklistDock.appendChild(elClSection);
      }
      elClSection.classList.add("active");
      elMapSection.classList.add("active");
      placeCoffeeLink(true);
      return;
    }

    if (elClSection.parentElement !== elShell) {
      elShell.insertBefore(elClSection, elMapSection);
    }

    const phase = lastFlight?.phase || "parked";
    const showMap =
      layoutOverride === "map" || (layoutOverride === "auto" && phase === "flying");

    elClSection.classList.toggle("active", !showMap);
    elMapSection.classList.toggle("active", showMap);
    placeCoffeeLink(false);
  }

  if (landscapeMQ.addEventListener) {
    landscapeMQ.addEventListener("change", () => updateLayoutVisibility());
  }

  function rebuildChecklistRows() {
    const profile = getChecklistProfile(aircraftId);
    const steps = profile.stages[activeStage] || [];
    const stageMeta = STAGE_ORDER.find((s) => s.id === activeStage);
    elStageTitle.textContent = stageMeta ? stageMeta.label : activeStage;

    elStageTabs.querySelectorAll(".cl-tab-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.stage === activeStage);
    });

    elClList.innerHTML = "";
    clRowCache = steps.map((step, idx) => {
      const row = document.createElement("button");
      row.type = "button";
      row.className = "cl-row";
      row.dataset.idx = String(idx);

      const badge = document.createElement("span");
      badge.className = "cl-check-badge";
      badge.textContent = String(idx + 1);

      const body = document.createElement("span");
      body.className = "cl-row-body";

      const title = document.createElement("span");
      title.className = "cl-row-title";
      title.textContent = step.title;
      body.appendChild(title);

      if (step.hint) {
        const hint = document.createElement("span");
        hint.className = "cl-row-hint";
        hint.textContent = step.hint;
        body.appendChild(hint);
      }

      const action = document.createElement("span");
      action.className = "cl-row-action";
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

    elStageProgress.textContent = `${doneCount} / ${clRowCache.length} done`;
  }

  function renderQuickRef() {
    const profile = getChecklistProfile(aircraftId);
    const items = (profile.quickref && profile.quickref[activeQuickRef]) || [];
    const meta = QUICKREF_TABS.find((t) => t.id === activeQuickRef);
    elQrTitle.textContent = meta ? meta.label : activeQuickRef;

    elQrTabs.querySelectorAll(".cl-tab-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.qr === activeQuickRef);
    });

    elQrGrid.innerHTML = "";
    for (const item of items) {
      const cell = document.createElement("div");
      cell.className = "qr-row";
      const lbl = document.createElement("span");
      lbl.className = "qr-lbl";
      lbl.textContent = item.label;
      const key = document.createElement("span");
      key.className = "qr-key";
      key.textContent = item.key;
      cell.appendChild(lbl);
      cell.appendChild(key);
      elQrGrid.appendChild(cell);
    }
  }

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

    // Nav header strip
    const awp = flight.active_waypoint;
    const homeActive = Boolean(awp && (awp.is_home || awp.index === 0));
    if (awp && !homeActive) {
      lastRouteWpIndex = awp.index;
    }

    elWpCard.classList.toggle("is-active-dest", Boolean(awp) && !homeActive);
    elHomeCard.classList.toggle("is-active-dest", homeActive);
    elWpBadge.textContent = homeActive ? "TAP FOR ROUTE" : "ACTIVE";
    elHomeBadge.textContent = homeActive ? "RTB ACTIVE" : "TAP FOR RTB";

    if (awp && !homeActive) {
      elWpLabel.textContent = `Waypoint ${awp.index}${awp.name ? ` — ${awp.name}` : ""}`;
      const eta = awp.eta ? `, ${awp.eta}` : "";
      elWpDist.textContent = `${awp.distance_km} km at ${String(awp.bearing_deg).padStart(3, "0")}°${eta}`;
      elWpTurn.textContent = formatTurnText(awp.turn);
    } else if (homeActive) {
      elWpLabel.textContent = `Route paused (WP ${lastRouteWpIndex})`;
      elWpDist.textContent = "Tap to resume route";
      elWpTurn.textContent = "Dest: Home (H)";
    } else {
      elWpLabel.textContent = "Waypoint";
      elWpDist.textContent = "No route loaded";
      elWpTurn.textContent = "--";
    }

    const home = flight.home;
    if (home) {
      elHomeLabel.textContent = home.name ? `Way home — ${home.name}` : "Way home";
      const hEta = homeActive && awp?.eta ? `, ${awp.eta}` : "";
      elHomeDist.textContent = `${home.distance_km} km at ${String(home.bearing_deg).padStart(3, "0")}°${hEta}`;
      elHomeTurn.textContent = formatTurnText(home.turn);
    } else {
      elHomeLabel.textContent = "Way home";
      elHomeDist.textContent = "--";
      elHomeTurn.textContent = "--";
    }

    // Map projection centered on aircraft (north-up)
    const spanKm = ZOOM_LEVELS_KM[zoomIndex] || 30;
    const pxPerKm = 360 / spanKm;
    const ringKm = Math.round(spanKm / 3);
    const ringR = ringKm * pxPerKm;
    rangeRing.setAttribute("r", ringR.toFixed(1));
    rangeLabel.textContent = `${ringKm} km`;
    scaleBar.setAttribute("d", `M 18 336 L 18 342 L ${(18 + ringR).toFixed(1)} 342 L ${(18 + ringR).toFixed(1)} 336`);
    scaleText.textContent = `${ringKm} km`;

    gAircraft.setAttribute("transform", `translate(320 180) rotate(${hdg.toFixed(1)})`);

    if (!hasPos || wps.length === 0) {
      routeLine.setAttribute("points", "");
      bearingLine.setAttribute("x2", "320");
      bearingLine.setAttribute("y2", "180");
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
        x: 320 + dxKm * pxPerKm,
        y: 180 - dyKm * pxPerKm,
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

    // Rebuild waypoint SVG nodes only if count changed; otherwise patch transforms/classes in place
    if (wpNodeCache.length !== pts.length) {
      gWaypoints.innerHTML = "";
      wpNodeCache = pts.map((p) => {
        const g = svgEl("g", { class: "map-wp-group" });
        const c = svgEl("circle", { r: 12, class: "map-wp-circle" });
        const t = svgEl("text", { y: 4, "text-anchor": "middle", class: "map-wp-text" });
        g.appendChild(c);
        g.appendChild(t);
        gWaypoints.appendChild(g);
        return { g, c, t };
      });
    }

    pts.forEach((p, i) => {
      const node = wpNodeCache[i];
      const isHome = Boolean(p.w.is_home);
      const isActive = Boolean(awp && p.w.index === awp.index);
      node.g.setAttribute("transform", `translate(${p.x.toFixed(1)} ${p.y.toFixed(1)})`);
      node.g.dataset.wpIndex = String(p.w.index);
      node.g.classList.toggle("is-active", isActive);
      node.g.classList.toggle("is-home", isHome);
      node.t.textContent = isHome ? "H" : String(p.w.index);
    });
  }

  // Initial render of shell
  rebuildChecklistRows();
  renderQuickRef();
  updateLayoutVisibility();

  return {
    setAircraft(meta) {
      if (!meta || !meta.id) return;
      if (meta.id !== aircraftId) {
        aircraftId = meta.id;
        aircraftLabel = meta.name || meta.short_name || meta.id;
        elAcName.textContent = aircraftLabel;
        rebuildChecklistRows();
        renderQuickRef();
        updateChecklistStates();
      }
    },
    setMode(newMode) {
      mode = newMode;
      elDemoBtn.hidden = mode !== "demo";
    },
    render(flight) {
      if (!flight) return;
      lastFlight = flight;

      const isFlying = flight.phase === "flying";
      elPhasePill.textContent = isFlying ? "Flying" : "Parked";
      elPhasePill.classList.toggle("phase-flying", isFlying);
      elPhasePill.classList.toggle("phase-parked", !isFlying);

      elSourcePill.textContent =
        flight.source === "live_export"
          ? "Live Export"
          : flight.source === "dcs_bios"
            ? "Live DCS-BIOS"
            : "Demo";
      elSourcePill.classList.toggle("is-live", flight.source !== "demo");

      elDemoBtn.hidden = mode !== "demo";
      elDemoBtn.textContent = isFlying ? "Test: Park 🅿" : "Test: Fly ✈";

      updateLayoutVisibility();
      updateChecklistStates();
      updateMap(flight);
    },
  };
}
