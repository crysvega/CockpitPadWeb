export function createGenericCockpitPanel(container, sendCmd) {
  container.innerHTML = `
    <div class="cockpit-3col-deck">
      <aside class="bezel-frame cockpit-side-dash" aria-label="Generic Left Dash">
        <div class="dash-col-title">ARM / LIGHTS</div>
        <button class="ck-btn amber dash-btn" data-panel="generic" data-ctrl="MASTER_CAUTION_RESET" id="genc-mc">MSTR CAUT<span class="btn-sub">RESET</span></button>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="MASTER_ARM" data-heavy="1" id="genc-marm">MASTER ARM<span class="btn-sub" id="genc-marm-v">SAFE</span></button>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="EXT_LIGHTS" id="genc-lights">EXT LIGHTS<span class="btn-sub" id="genc-lights-v">DIM</span></button>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="NVG_MODE" id="genc-nvg">NVG MODE<span class="btn-sub" id="genc-nvg-v">OFF</span></button>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="LAMP_TEST" id="genc-lamptest">LAMP TEST<span class="btn-sub" id="genc-lamptest-v">OFF</span></button>
      </aside>

      <div class="bezel-frame cockpit-center-deck">
        <div class="panel-header compact-head">
          <span class="panel-title">GENERIC DCS — UNIVERSAL COCKPIT</span>
          <span class="panel-subtitle" id="genc-badge">ANY DCS MODULE</span>
        </div>

        <div class="combat-alerts compact-row" id="genc-alerts">
          <span class="alert-pill" id="genc-al-mw">MSTR WARN</span>
          <span class="alert-pill" id="genc-al-mc">MSTR CAUT</span>
          <span class="alert-pill" id="genc-al-fl">FIRE L</span>
          <span class="alert-pill" id="genc-al-fr">FIRE R</span>
          <span class="alert-pill" id="genc-al-hyd">HYD</span>
          <span class="alert-pill" id="genc-al-bingo">BINGO</span>
          <span class="alert-pill" id="genc-al-fcs">FCS</span>
        </div>

        <div class="compact-section-lbl">QUICK COMMS</div>
        <div class="ufc-bottom-row compact-bottom">
          <div class="ufc-comm-box">
            <button class="ck-btn" data-panel="radios" data-ctrl="COMM1_PRESET_DEC">&minus;</button>
            <div class="crt-display ufc-comm-display" id="genc-c1">251.000</div>
            <button class="ck-btn" data-panel="radios" data-ctrl="COMM1_PRESET_INC">+</button>
            <button class="ck-btn" data-panel="radios" data-ctrl="COMM1_SWAP">SWAP</button>
          </div>
          <div class="ufc-comm-box">
            <button class="ck-btn" data-panel="radios" data-ctrl="COMM2_PRESET_DEC">&minus;</button>
            <div class="crt-display ufc-comm-display" id="genc-c2">127.500</div>
            <button class="ck-btn" data-panel="radios" data-ctrl="COMM2_PRESET_INC">+</button>
            <button class="ck-btn" data-panel="radios" data-ctrl="COMM2_SWAP">SWAP</button>
          </div>
        </div>
      </div>

      <aside class="bezel-frame cockpit-side-dash" aria-label="Generic Right Dash">
        <div class="dash-col-title">GEAR / SYS</div>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="LANDING_GEAR" data-heavy="1" id="genc-gear">GEAR<span class="btn-sub" id="genc-gear-v">DOWN</span></button>
        <div class="dash-pair">
          <button class="ck-btn" data-panel="generic" data-ctrl="FLAPS" data-heavy="1" id="genc-flaps">FLAPS<span class="btn-sub" id="genc-flaps-v">AUTO</span></button>
          <button class="ck-btn" data-panel="generic" data-ctrl="HOOK" data-heavy="1" id="genc-hook">HOOK<span class="btn-sub" id="genc-hook-v">UP</span></button>
        </div>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="CANOPY" data-heavy="1" id="genc-canopy">CANOPY<span class="btn-sub" id="genc-canopy-v">CLOSED</span></button>
        <div class="dash-pair">
          <button class="ck-btn" data-panel="generic" data-ctrl="APU" data-heavy="1" id="genc-apu">APU<span class="btn-sub" id="genc-apu-v">OFF</span></button>
          <button class="ck-btn" data-panel="generic" data-ctrl="FUEL_DUMP" data-heavy="1" id="genc-fuel">DUMP<span class="btn-sub" id="genc-fuel-v">OFF</span></button>
        </div>
      </aside>
    </div>
`;

  container.addEventListener("pointerdown", (ev) => {
    
    const btn = ev.target.closest("button[data-ctrl]");
    if (!btn) return;
    ev.preventDefault();
    sendCmd(btn.dataset.panel || "generic", btn.dataset.ctrl, null, btn.dataset.heavy === "1");
  });

  const $ = (id) => container.querySelector("#" + id);

  return {
    setRawAircraftName(rawName) {
      $("genc-badge").textContent = rawName ? `LIVE MODULE: ${rawName}` : "ANY DCS AIRCRAFT";
    },
    render(fullState) {
      if (!fullState) return;
      const g = fullState.generic;
      const r = fullState.radios;
      if (r?.comm1) $("genc-c1").textContent = `C1 CH${r.comm1.preset} ${r.comm1.active_freq}`;
      if (r?.comm2) $("genc-c2").textContent = `C2 CH${r.comm2.preset} ${r.comm2.active_freq}`;
      if (!g) return;
      const sw = g.switches;
      const lt = g.lights;

      $("genc-marm-v").textContent = sw.master_arm;
      $("genc-marm").classList.toggle("danger", sw.master_arm === "ARM");
      $("genc-gear-v").textContent = sw.landing_gear;
      $("genc-gear").classList.toggle("lit", sw.landing_gear === "DOWN");
      $("genc-gear").classList.toggle("amber", sw.landing_gear === "TRANSIT");
      $("genc-hook-v").textContent = sw.hook;
      $("genc-hook").classList.toggle("amber", sw.hook === "DOWN");
      $("genc-flaps-v").textContent = sw.flaps;
      $("genc-flaps").classList.toggle("amber", sw.flaps !== "AUTO");
      $("genc-canopy-v").textContent = sw.canopy;
      $("genc-canopy").classList.toggle("amber", sw.canopy === "OPEN");
      $("genc-fuel-v").textContent = sw.fuel_dump;
      $("genc-fuel").classList.toggle("danger", sw.fuel_dump === "ON");
      $("genc-lights-v").textContent = sw.ext_lights;
      $("genc-lights").classList.toggle("lit", sw.ext_lights !== "OFF");
      $("genc-apu-v").textContent = sw.apu;
      $("genc-apu").classList.toggle("lit", sw.apu === "ON");
      $("genc-nvg-v").textContent = sw.nvg_mode;
      $("genc-nvg").classList.toggle("lit", sw.nvg_mode === "ON");
      $("genc-lamptest-v").textContent = sw.lamp_test ? "ON" : "OFF";
      $("genc-lamptest").classList.toggle("amber", !!sw.lamp_test);

      $("genc-mc").classList.toggle("amber-lit", !!lt.master_caution || !!lt.master_warning);
      $("genc-al-mw").classList.toggle("red-on", !!lt.master_warning);
      $("genc-al-mc").classList.toggle("amber-on", !!lt.master_caution);
      $("genc-al-fl").classList.toggle("red-on", !!lt.fire_l);
      $("genc-al-fr").classList.toggle("red-on", !!lt.fire_r);
      $("genc-al-hyd").classList.toggle("amber-on", !!lt.hyd);
      $("genc-al-bingo").classList.toggle("amber-on", !!lt.bingo);
      $("genc-al-fcs").classList.toggle("amber-on", !!lt.fcs);
    },
  };
}
