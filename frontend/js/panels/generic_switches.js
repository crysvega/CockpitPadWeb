const ANNUNCIATORS = [
  { key: "master_warning", label: "MASTER WARN", severity: "red" },
  { key: "master_caution", label: "MASTER CAUT", severity: "amber" },
  { key: "fire_l", label: "FIRE LEFT", severity: "red" },
  { key: "fire_r", label: "FIRE RIGHT", severity: "red" },
  { key: "apu_fire", label: "APU FIRE", severity: "red" },
  { key: "bleed_air", label: "BLEED AIR", severity: "amber" },
  { key: "hyd", label: "HYD PRESS", severity: "amber" },
  { key: "bingo", label: "BINGO FUEL", severity: "amber" },
  { key: "fcs", label: "FCS", severity: "amber" },
  { key: "l_gen", label: "L GEN", severity: "amber" },
  { key: "r_gen", label: "R GEN", severity: "amber" },
];

export function createGenericSwitchesPanel(container, sendCmd) {
  container.innerHTML = `
    <div class="bezel-frame">
      <div class="panel-header">
        <span class="panel-title">GENERIC COCKPIT SWITCHES &amp; CAUTION / WARNING MATRIX</span>
        <span class="panel-subtitle" id="generic-ac-badge">TAP ANY LAMP IN DEMO MODE TO SIMULATE FAULT</span>
      </div>

      <div class="generic-layout">
        <div class="switch-bank">
          <div class="switch-card guarded">
            <div class="switch-label">MASTER ARM</div>
            <div class="switch-state" id="sw-master_arm">SAFE</div>
            <button class="ck-btn danger" data-ctrl="MASTER_ARM">TOGGLE</button>
          </div>

          <div class="switch-card">
            <div class="switch-label">LANDING GEAR</div>
            <div class="gear-leds">
              <span class="gear-led" id="gear-n"></span>
              <span class="gear-led" id="gear-l"></span>
              <span class="gear-led" id="gear-r"></span>
            </div>
            <div class="switch-state" id="sw-landing_gear">DOWN</div>
            <button class="ck-btn" data-ctrl="LANDING_GEAR">CYCLE</button>
          </div>

          <div class="switch-card">
            <div class="switch-label">ARRESTING HOOK</div>
            <div class="switch-state" id="sw-hook">UP</div>
            <button class="ck-btn" data-ctrl="HOOK">TOGGLE</button>
          </div>

          <div class="switch-card">
            <div class="switch-label">FLAPS</div>
            <div class="switch-state" id="sw-flaps">AUTO</div>
            <button class="ck-btn" data-ctrl="FLAPS">STEP</button>
          </div>

          <div class="switch-card">
            <div class="switch-label">CANOPY</div>
            <div class="switch-state" id="sw-canopy">CLOSED</div>
            <button class="ck-btn" data-ctrl="CANOPY">OPEN / CLOSE</button>
          </div>

          <div class="switch-card guarded">
            <div class="switch-label">FUEL DUMP</div>
            <div class="switch-state" id="sw-fuel_dump">OFF</div>
            <button class="ck-btn amber" data-ctrl="FUEL_DUMP">TOGGLE</button>
          </div>

          <div class="switch-card">
            <div class="switch-label">EXT LIGHTS</div>
            <div class="switch-state" id="sw-ext_lights">DIM</div>
            <button class="ck-btn" data-ctrl="EXT_LIGHTS">STEP</button>
          </div>

          <div class="switch-card">
            <div class="switch-label">APU</div>
            <div class="switch-state" id="sw-apu">OFF</div>
            <button class="ck-btn" data-ctrl="APU">START / OFF</button>
          </div>

          <div class="switch-card">
            <div class="switch-label">NVG MODE</div>
            <div class="switch-state" id="sw-nvg_mode">OFF</div>
            <button class="ck-btn" data-ctrl="NVG_MODE">TOGGLE</button>
          </div>
        </div>

        <div class="annunciator-panel">
          <div class="switch-label" style="text-align:left;">CAUTION / WARNING ANNUNCIATOR PANEL</div>
          <div class="annunciator-grid">
            ${ANNUNCIATORS.map((a) => `
              <button class="annun-lamp" id="lamp-${a.key}" data-fault="${a.key}" data-sev="${a.severity}">${a.label}</button>
            `).join("")}
          </div>
          <div class="annun-actions">
            <button class="ck-btn amber" data-ctrl="MASTER_CAUTION_RESET">MASTER CAUT RST</button>
            <button class="ck-btn" data-ctrl="LAMP_TEST" id="lamp-test-btn">LAMP TEST</button>
          </div>
        </div>
      </div>
    </div>
  `;

  container.addEventListener("pointerdown", (ev) => {
    const btn = ev.target.closest("[data-ctrl]");
    if (btn) {
      ev.preventDefault();
      sendCmd("generic", btn.dataset.ctrl, null, true);
      return;
    }
    const lamp = ev.target.closest("[data-fault]");
    if (lamp) {
      ev.preventDefault();
      sendCmd("generic", "TOGGLE_FAULT", lamp.dataset.fault, false);
    }
  });

  return {
    setAircraft(meta) {
      const badge = container.querySelector("#generic-ac-badge");
      if (badge && meta) badge.textContent = `${meta.name.toUpperCase()} — TAP ANY LAMP IN DEMO MODE`;
    },
    render(state) {
      const sw = state.switches || {};
      const lt = state.lights || {};

      Object.entries(sw).forEach(([k, v]) => {
        const el = container.querySelector(`#sw-${k}`);
        if (!el) return;
        el.textContent = String(v);
        el.classList.remove("on", "arm", "transit");
        if (v === "ARM" || v === "OPEN") el.classList.add("arm");
        else if (v === "TRANSIT") el.classList.add("transit");
        else if (v === "ON" || v === "DOWN" || v === "BRIGHT" || v === "FULL") el.classList.add("on");
      });

      const gearState = sw.landing_gear;
      const lampTest = Boolean(sw.lamp_test);
      ["gear-n", "gear-l", "gear-r"].forEach((id) => {
        const led = container.querySelector(`#${id}`);
        led.classList.remove("down", "transit");
        if (lampTest || gearState === "DOWN") led.classList.add("down");
        else if (gearState === "TRANSIT") led.classList.add("transit");
      });

      ANNUNCIATORS.forEach((a) => {
        const lamp = container.querySelector(`#lamp-${a.key}`);
        const isLit = Boolean(lt[a.key]);
        lamp.classList.toggle("lit-red", isLit && a.severity === "red");
        lamp.classList.toggle("lit-amber", isLit && a.severity === "amber");
      });

      container.querySelector("#lamp-test-btn").classList.toggle("lit", lampTest);
    },
  };
}
