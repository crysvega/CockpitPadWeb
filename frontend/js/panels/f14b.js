export function createF14BPanel(container, sendCmd) {
  container.innerHTML = `
    <div class="cockpit-3col-deck">
      <aside class="bezel-frame cockpit-side-dash" aria-label="F-14B ACM Left Dash">
        <div class="dash-col-title">ACM PANEL</div>
        <button class="ck-btn amber dash-btn" data-ctrl="MASTER_CAUTION_RESET" id="f14-mc">MSTR CAUT<span class="btn-sub">RESET</span></button>
        <button class="ck-btn dash-btn" data-ctrl="MASTER_ARM" data-heavy="1" id="f14-marm">MASTER ARM<span class="btn-sub" id="f14-marm-v">SAFE</span></button>
        <button class="ck-btn dash-btn" data-ctrl="ACM_GUARD" data-heavy="1" id="f14-guard">ACM GUARD<span class="btn-sub" id="f14-guard-v">CLOSED</span></button>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="SW_COOL" id="f14-swcool">SW COOL<span class="btn-sub" id="f14-swcool-v">OFF</span></button>
          <button class="ck-btn" data-ctrl="MSL_PREP" id="f14-mslprep">MSL PREP<span class="btn-sub" id="f14-mslprep-v">OFF</span></button>
        </div>
        <button class="ck-btn dash-btn" data-ctrl="GUN_RATE" id="f14-gunrate">GUN RATE<span class="btn-sub" id="f14-gunrate-v">HIGH</span></button>
      </aside>

      <div class="bezel-frame cockpit-center-deck">
        <div class="panel-header compact-head">
          <span class="panel-title">F-14B TOMCAT — ACM &amp; SWEEP</span>
          <div class="combat-alerts fa18-head-alerts">
            <span class="alert-pill" id="f14-lt-mc">MSTR CAUT</span>
            <span class="alert-pill" id="f14-lt-launch">LAUNCH</span>
            <span class="alert-pill" id="f14-lt-lock">LOCK</span>
            <span class="alert-pill" id="f14-lt-shoot">HOT TRIG</span>
          </div>
          <span class="panel-subtitle" id="f14-badge">WPN: OFF | SWEEP: 20°</span>
        </div>

        <div class="compact-section-lbl">WEAPON SELECTOR</div>
        <div class="btn-row-5 compact-row">
          ${["OFF", "GUN", "SW", "SP", "PH"].map((w) => `<button class="ck-btn" data-ctrl="WPN_SELECT" data-val="${w}" id="f14-wpn-${w}">${w}</button>`).join("")}
        </div>

        <div class="compact-section-lbl">WING SWEEP</div>
        <div class="crt-display compact-sp" id="f14-sweep-disp">AUTO — 20°</div>
        <div class="btn-row-6 compact-row">
          <button class="ck-btn" data-ctrl="WING_SWEEP_MODE" data-val="AUTO" id="f14-sw-AUTO">AUTO</button>
          <button class="ck-btn" data-ctrl="WING_SWEEP_MODE" data-val="MAN" id="f14-sw-MAN">MAN</button>
          <button class="ck-btn" data-ctrl="WING_SWEEP_MODE" data-val="BOMB" id="f14-sw-BOMB">BOMB</button>
          <button class="ck-btn amber" data-ctrl="WING_SWEEP_MODE" data-val="EMERG" id="f14-sw-EMERG">EMERG</button>
          <button class="ck-btn" data-ctrl="WING_SWEEP_DEC">FWD &minus;</button>
          <button class="ck-btn" data-ctrl="WING_SWEEP_INC">AFT +</button>
        </div>

        <div class="compact-section-lbl">TACAN &amp; PRESETS</div>
        <div class="ufc-bottom-row compact-bottom">
          <div class="ufc-comm-box">
            <button class="ck-btn" data-ctrl="TACAN_CH_DEC">&minus;</button>
            <div class="crt-display ufc-comm-display" id="f14-tcn-disp">74X</div>
            <button class="ck-btn" data-ctrl="TACAN_CH_INC">+</button>
            <button class="ck-btn" data-ctrl="TACAN_BAND" id="f14-tcn-band">X</button>
            <button class="ck-btn" data-ctrl="TACAN_MODE" id="f14-tcn-mode">T/R</button>
          </div>
          <div class="ufc-comm-box">
            <button class="ck-btn" data-ctrl="UHF_PRESET_DEC">&minus;</button>
            <div><div class="switch-label">UHF</div><div class="crt-display ufc-comm-display" id="f14-uhf">1</div></div>
            <button class="ck-btn" data-ctrl="UHF_PRESET_INC">+</button>
          </div>
          <div class="ufc-comm-box">
            <button class="ck-btn" data-ctrl="VHF_PRESET_DEC">&minus;</button>
            <div><div class="switch-label">VHF</div><div class="crt-display ufc-comm-display" id="f14-vhf">1</div></div>
            <button class="ck-btn" data-ctrl="VHF_PRESET_INC">+</button>
          </div>
        </div>
      </div>

      <aside class="bezel-frame cockpit-side-dash" aria-label="F-14B Right Dash">
        <div class="dash-col-title">GEAR / HOOK</div>
        <button class="ck-btn dash-btn" data-ctrl="GEAR" data-heavy="1" id="f14-gear">LANDING GEAR<span class="btn-sub" id="f14-gear-v">DOWN</span></button>
        <button class="ck-btn dash-btn" data-ctrl="HOOK" data-heavy="1" id="f14-hook">ARREST HOOK<span class="btn-sub" id="f14-hook-v">UP</span></button>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="FLAPS" data-heavy="1">FLAPS<span class="btn-sub">TOGGLE</span></button>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="CANOPY" data-heavy="1">CANOPY<span class="btn-sub">OPEN/CLOSE</span></button>
      </aside>
    </div>
`;

  container.addEventListener("pointerdown", (ev) => {
    const genBtn = ev.target.closest("button[data-panel='generic']");
    if (genBtn) {
      ev.preventDefault();
      sendCmd("generic", genBtn.dataset.ctrl, null, genBtn.dataset.heavy === "1");
      return;
    }
    const btn = ev.target.closest("button[data-ctrl]");
    if (!btn) return;
    ev.preventDefault();
    sendCmd("f14b", btn.dataset.ctrl, btn.dataset.val ?? null, btn.dataset.heavy === "1");
  });

  const $ = (id) => container.querySelector("#" + id);

  return {
    render(s) {
      if (!s) return;
      $("f14-badge").textContent = `WPN: ${s.weapon} | SWEEP: ${s.wing_sweep_angle}° ${s.wing_sweep_mode}`;
      $("f14-marm-v").textContent = s.master_arm;
      $("f14-marm").classList.toggle("danger", s.master_arm === "ARM");
      $("f14-guard-v").textContent = s.acm_guard;
      $("f14-guard").classList.toggle("amber", s.acm_guard === "OPEN");
      $("f14-swcool-v").textContent = s.sw_cool;
      $("f14-swcool").classList.toggle("lit", s.sw_cool === "ON");
      $("f14-mslprep-v").textContent = s.msl_prep;
      $("f14-mslprep").classList.toggle("lit", s.msl_prep === "ON");
      $("f14-gunrate-v").textContent = s.gun_rate;

      ["OFF", "GUN", "SW", "SP", "PH"].forEach(w => {
        $("f14-wpn-" + w)?.classList.toggle("lit", s.weapon === w);
      });

      $("f14-lt-mc").classList.toggle("amber-on", !!s.lights?.master_caution);
      $("f14-lt-launch").classList.toggle("red-on", !!s.lights?.launch);
      $("f14-lt-lock").classList.toggle("green-on", !!s.lights?.lock);
      $("f14-lt-shoot").classList.toggle("green-on", !!s.lights?.shoot);

      $("f14-gear-v").textContent = s.gear;
      $("f14-gear").classList.toggle("lit", s.gear === "DOWN");
      $("f14-hook-v").textContent = s.hook;
      $("f14-hook").classList.toggle("amber", s.hook === "DOWN");

      $("f14-sweep-disp").textContent = `${s.wing_sweep_angle}° — ${s.wing_sweep_mode}`;
      ["AUTO", "MAN", "BOMB", "EMERG"].forEach(m => {
        $("f14-sw-" + m)?.classList.toggle("lit", s.wing_sweep_mode === m);
      });

      $("f14-tcn-disp").textContent = `${String(s.tacan_ch).padStart(3,"0")}${s.tacan_band} — ${s.tacan_mode}`;
      $("f14-uhf").textContent = `UHF P${s.uhf_preset} ${s.uhf_freq}`;
      $("f14-vhf").textContent = `V/UHF P${s.vhf_preset} ${s.vhf_freq}`;
    },
  };
}
