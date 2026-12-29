export function createFC3Panel(container, sendCmd) {
  const modes = [
    ["NAV (1)", "MODE_NAV", "NAV"],
    ["BVR (2)", "MODE_BVR", "BVR"],
    ["VS (3)", "MODE_VS", "VS"],
    ["BORE (4)", "MODE_BORE", "BORE"],
    ["HELMET (5)", "MODE_HELMET", "HELMET"],
    ["FI0 (6)", "MODE_FI0", "FI0"],
    ["A-G (7)", "MODE_AG", "A-G"],
  ];

  container.innerHTML = `
    <div class="cockpit-3col-deck">
      <aside class="bezel-frame cockpit-side-dash" aria-label="FC3 Left Dash">
        <div class="dash-col-title">WEAPONS</div>
        <button class="ck-btn dash-btn" data-ctrl="CANNON" data-heavy="1" id="fc3-cannon">CANNON<span class="btn-sub" id="fc3-cannon-v">OFF</span></button>
        <button class="ck-btn dash-btn" data-ctrl="NEXT_WPN" id="fc3-wpn">NEXT WPN<span class="btn-sub" id="fc3-wpn-v">R-73</span></button>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="SALVO" id="fc3-salvo">SALVO<span class="btn-sub" id="fc3-salvo-v">OFF</span></button>
          <button class="ck-btn" data-ctrl="RIPPLE" id="fc3-ripple">RIPPLE<span class="btn-sub" id="fc3-ripple-v">SINGLE</span></button>
        </div>
        <button class="ck-btn dash-btn" data-ctrl="LASER" id="fc3-laser">LASER / EKRAN</button>
        <button class="ck-btn danger dash-btn" data-ctrl="JETTISON" data-heavy="1">JETTISON</button>
      </aside>

      <div class="bezel-frame cockpit-center-deck">
        <div class="panel-header compact-head">
          <span class="panel-title">FC3 / SU-25T — MASTER MODES &amp; AP</span>
          <span class="panel-subtitle" id="fc3-badge">MODE: NAV | WPN: R-73</span>
        </div>

        <div class="crt-display ufc-scratchpad compact-sp" id="fc3-hud">NAV  WPN:R-73    AP:OFF</div>

        <div class="compact-section-lbl">MASTER MODES</div>
        <div class="btn-row-4 compact-row">
          ${modes.map(([lbl, ctrl, key]) => `<button class="ck-btn" data-ctrl="${ctrl}" id="fc3-m-${key}">${lbl}</button>`).join("")}
        </div>

        <div class="compact-section-lbl">SENSORS &amp; COUNTERMEASURES</div>
        <div class="btn-row-5 compact-row">
          <button class="ck-btn amber" data-ctrl="CHAFF" data-heavy="1" id="fc3-chaff">CHAFF<span class="btn-sub" id="fc3-chaff-v">96</span></button>
          <button class="ck-btn danger" data-ctrl="FLARE" data-heavy="1" id="fc3-flare">FLARE<span class="btn-sub" id="fc3-flare-v">96</span></button>
          <button class="ck-btn" data-ctrl="ECM" id="fc3-ecm">ECM</button>
          <button class="ck-btn" data-ctrl="RADAR" id="fc3-radar">RADAR</button>
          <button class="ck-btn" data-ctrl="EOS" id="fc3-eos">EOS</button>
        </div>

        <div class="compact-section-lbl">AUTOPILOT</div>
        <div class="btn-row-5 compact-row">
          ${["ATT", "ALT", "BARO", "ROUTE", "OFF"].map((ap) => `<button class="ck-btn" data-ctrl="AP_${ap}" id="fc3-ap-${ap}">AP ${ap}</button>`).join("")}
        </div>
      </div>

      <aside class="bezel-frame cockpit-side-dash" aria-label="FC3 Right Dash">
        <div class="dash-col-title">GEAR / SYS</div>
        <button class="ck-btn dash-btn" data-ctrl="GEAR" data-heavy="1" id="fc3-gear">GEAR<span class="btn-sub" id="fc3-gear-v">DOWN</span></button>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="FLAPS" data-heavy="1" id="fc3-flaps">FLAPS<span class="btn-sub" id="fc3-flaps-v">UP</span></button>
          <button class="ck-btn" data-ctrl="HOOK" data-heavy="1" id="fc3-hook">HOOK<span class="btn-sub" id="fc3-hook-v">UP</span></button>
        </div>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="AIRBRAKE" data-heavy="1" id="fc3-ab">BRK<span class="btn-sub" id="fc3-ab-v">IN</span></button>
          <button class="ck-btn amber" data-ctrl="CHUTE" data-heavy="1" id="fc3-chute">CHUTE</button>
        </div>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="NAV_LIGHTS" id="fc3-navlt">NAV<span class="btn-sub" id="fc3-navlt-v">ON</span></button>
          <button class="ck-btn" data-ctrl="LDG_LIGHTS" id="fc3-ldglt">LDG<span class="btn-sub" id="fc3-ldglt-v">OFF</span></button>
        </div>
        <button class="ck-btn dash-btn" data-ctrl="ENG_START" data-heavy="1" id="fc3-eng">ENG<span class="btn-sub" id="fc3-eng-v">RUN</span></button>
      </aside>
    </div>
`;

  container.addEventListener("pointerdown", (ev) => {
    
    const btn = ev.target.closest("button[data-ctrl]");
    if (!btn) return;
    ev.preventDefault();
    sendCmd("fc3", btn.dataset.ctrl, null, btn.dataset.heavy === "1");
  });

  const $ = (id) => container.querySelector("#" + id);

  return {
    render(s) {
      if (!s) return;
      $("fc3-badge").textContent = `MODE: ${s.master_mode} | WPN: ${s.cannon ? "GUN" : s.weapon}`;
      $("fc3-hud").textContent = s.hud_text || "";

      modes.forEach(([,, key]) => $("fc3-m-" + key)?.classList.toggle("lit", s.master_mode === key));
      $("fc3-cannon-v").textContent = s.cannon ? "ON" : "OFF";
      $("fc3-cannon").classList.toggle("danger", !!s.cannon);
      $("fc3-wpn-v").textContent = s.weapon;
      $("fc3-salvo-v").textContent = s.salvo ? "ON" : "OFF";
      $("fc3-salvo").classList.toggle("amber", !!s.salvo);
      $("fc3-ripple-v").textContent = s.ripple;
      $("fc3-laser").classList.toggle("lit", !!s.laser);
      $("fc3-chaff-v").textContent = String(s.chaff);
      $("fc3-flare-v").textContent = String(s.flare);
      $("fc3-ecm").classList.toggle("lit", !!s.ecm);
      $("fc3-radar").classList.toggle("lit", !!s.radar);
      $("fc3-eos").classList.toggle("lit", !!s.eos);

      ["ATT", "ALT", "BARO", "ROUTE", "OFF"].forEach(ap => {
        $("fc3-ap-" + ap)?.classList.toggle("lit", s.ap_mode === ap && ap !== "OFF");
      });

      $("fc3-gear-v").textContent = s.gear;
      $("fc3-gear").classList.toggle("lit", s.gear === "DOWN");
      $("fc3-hook-v").textContent = s.hook;
      $("fc3-hook").classList.toggle("amber", s.hook === "DOWN");
      $("fc3-flaps-v").textContent = s.flaps;
      $("fc3-flaps").classList.toggle("amber", s.flaps !== "UP");
      $("fc3-ab-v").textContent = s.airbrake;
      $("fc3-ab").classList.toggle("amber", s.airbrake === "OUT");
      $("fc3-chute").classList.toggle("danger", !!s.chute);
      $("fc3-navlt-v").textContent = s.nav_lights;
      $("fc3-navlt").classList.toggle("lit", s.nav_lights === "ON");
      $("fc3-ldglt-v").textContent = s.ldg_lights;
      $("fc3-ldglt").classList.toggle("lit", s.ldg_lights === "ON");
      $("fc3-eng-v").textContent = s.eng_start;
      $("fc3-eng").classList.toggle("lit", s.eng_start === "RUN");
    },
  };
}
