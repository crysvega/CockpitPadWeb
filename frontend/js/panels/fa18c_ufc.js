export function createFA18CUFCPanel(container, sendCmd) {
  container.innerHTML = `
    <div class="fa18-cockpit-deck">
      <!-- LEFT FRONT DASH (real F/A-18C left of UFC) -->
      <aside class="bezel-frame fa18-side-dash fa18-left-dash" aria-label="Left Front Dash">
        <div class="fa18-dash-title">LEFT DASH</div>
        <button class="ck-btn amber fa18-dash-btn" data-ctrl="MASTER_CAUTION_RESET" id="fa18-mc-rst">
          MASTER CAUTION
          <span class="btn-sub">RESET</span>
        </button>
        <button class="ck-btn fa18-dash-btn" data-ctrl="MASTER_ARM" data-heavy="1" id="fa18-marm">
          MASTER ARM
          <span class="btn-sub" id="fa18-marm-v">SAFE</span>
        </button>
        <div class="fa18-dash-pair">
          <button class="ck-btn" data-ctrl="MASTER_MODE_AA" id="fa18-aa">A/A</button>
          <button class="ck-btn" data-ctrl="MASTER_MODE_AG" id="fa18-ag">A/G</button>
        </div>
        <button class="ck-btn fa18-dash-btn" data-ctrl="FCS_RESET" id="fa18-fcs-rst">FCS RESET</button>
        <div class="ck-indicator fa18-dash-btn" id="fa18-ebrake" role="status" aria-live="polite" title="Parking brake status (read-only)">
          E-BRAKE
          <span class="btn-sub" id="fa18-ebrake-v">REL</span>
        </div>
        <button class="ck-btn fa18-dash-btn" data-ctrl="LDG_TAXI" id="fa18-ldg-taxi">
          LDG / TAXI LT
          <span class="btn-sub" id="fa18-ldg-taxi-v">OFF</span>
        </button>
      </aside>

      <!-- CENTER — AUTHENTIC F/A-18C UPFRONT CONTROLLER (UFC) -->
      <div class="bezel-frame fa18-ufc-center">
        <div class="panel-header fa18-ufc-head">
          <span class="panel-title">F/A-18C HORNET — UFC</span>
          <div class="combat-alerts fa18-head-alerts">
            <span class="alert-pill" id="fa18-al-mc">MSTR CAUT</span>
            <span class="alert-pill" id="fa18-al-fl">FIRE L</span>
            <span class="alert-pill" id="fa18-al-fr">FIRE R</span>
            <span class="alert-pill" id="fa18-al-bingo">BINGO</span>
            <span class="alert-pill" id="fa18-al-fcs">FCS</span>
          </div>
          <span class="panel-subtitle" id="ufc-mode-badge">MODE: TCN</span>
        </div>

        <div class="ufc-grid">
          <div class="ufc-left">
            <div class="crt-display ufc-scratchpad">
              <span class="ufc-sp-cell" id="ufc-sp-1">T</span>
              <span class="ufc-sp-cell" id="ufc-sp-2">C</span>
              <span class="ufc-sp-cell ufc-sp-num" id="ufc-sp-num">74X</span>
            </div>

            <div class="ufc-keypad">
              <button class="ck-btn" data-ctrl="UFC_1">1</button>
              <button class="ck-btn" data-ctrl="UFC_2">2<span class="btn-sub">N</span></button>
              <button class="ck-btn" data-ctrl="UFC_3">3</button>
              <button class="ck-btn" data-ctrl="UFC_4">4<span class="btn-sub">W</span></button>
              <button class="ck-btn" data-ctrl="UFC_5">5</button>
              <button class="ck-btn" data-ctrl="UFC_6">6<span class="btn-sub">E</span></button>
              <button class="ck-btn" data-ctrl="UFC_7">7</button>
              <button class="ck-btn" data-ctrl="UFC_8">8<span class="btn-sub">S</span></button>
              <button class="ck-btn" data-ctrl="UFC_9">9</button>
              <button class="ck-btn amber" data-ctrl="UFC_CLR">CLR</button>
              <button class="ck-btn" data-ctrl="UFC_0">0<span class="btn-sub">-</span></button>
              <button class="ck-btn lit" data-ctrl="UFC_ENT">ENT</button>
            </div>
          </div>

          <div class="ufc-right">
            <div class="ufc-options">
              ${[1, 2, 3, 4, 5].map((i) => `
                <div class="ufc-opt-row">
                  <button class="ck-btn" data-ctrl="UFC_OS${i}">OS${i}</button>
                  <div class="crt-display ufc-opt-window">
                    <span class="ufc-cue" id="ufc-cue-${i}"></span>
                    <span id="ufc-opt-${i}"></span>
                  </div>
                </div>
              `).join("")}
            </div>
          </div>
        </div>

        <div class="ufc-funcs">
          <button class="ck-btn" data-ctrl="UFC_AP" data-func="A/P">A/P</button>
          <button class="ck-btn" data-ctrl="UFC_IFF" data-func="IFF">IFF</button>
          <button class="ck-btn" data-ctrl="UFC_TCN" data-func="TCN">TCN</button>
          <button class="ck-btn" data-ctrl="UFC_ILS" data-func="ILS">ILS</button>
          <button class="ck-btn" data-ctrl="UFC_DL" data-func="D/L">D/L</button>
          <button class="ck-btn" data-ctrl="UFC_BCN" data-func="BCN">BCN</button>
          <button class="ck-btn amber" data-ctrl="UFC_ONOFF" id="ufc-onoff-btn">ON/OFF</button>
        </div>

        <div class="ufc-bottom-row">
          <div class="ufc-comm-box">
            <button class="ck-btn" data-ctrl="UFC_COMM1_DEC">&minus;</button>
            <div>
              <div class="switch-label">COMM 1</div>
              <div class="crt-display ufc-comm-display" id="ufc-comm1">1</div>
            </div>
            <button class="ck-btn" data-ctrl="UFC_COMM1_INC">+</button>
            <button class="ck-btn" data-ctrl="UFC_COMM1_PULL">PULL</button>
          </div>

          <div class="ufc-aux-group">
            <button class="ck-btn" data-ctrl="UFC_ADF" id="ufc-adf-btn">ADF<span class="btn-sub" id="ufc-adf-val">OFF</span></button>
            <button class="ck-btn" data-ctrl="UFC_EMCON" id="ufc-emcon-btn">EMCON</button>
            <button class="ck-btn" data-ctrl="UFC_IP" id="ufc-ip-btn">IP</button>
          </div>

          <div class="ufc-comm-box">
            <button class="ck-btn" data-ctrl="UFC_COMM2_DEC">&minus;</button>
            <div>
              <div class="switch-label">COMM 2</div>
              <div class="crt-display ufc-comm-display" id="ufc-comm2">5</div>
            </div>
            <button class="ck-btn" data-ctrl="UFC_COMM2_INC">+</button>
            <button class="ck-btn" data-ctrl="UFC_COMM2_PULL">PULL</button>
          </div>
        </div>
      </div>

      <!-- RIGHT FRONT DASH (real F/A-18C right/lower-right of UFC) -->
      <aside class="bezel-frame fa18-side-dash fa18-right-dash" aria-label="Right Front Dash">
        <div class="fa18-dash-title">RIGHT DASH</div>
        <button class="ck-btn fa18-dash-btn" data-ctrl="GEAR" data-heavy="1" id="fa18-gear">
          LANDING GEAR
          <span class="btn-sub" id="fa18-gear-v">DOWN</span>
        </button>
        <button class="ck-btn fa18-dash-btn" data-ctrl="FLAPS" data-heavy="1" id="fa18-flaps">
          FLAPS
          <span class="btn-sub" id="fa18-flaps-v">AUTO</span>
        </button>
        <button class="ck-btn fa18-dash-btn" data-ctrl="HOOK" data-heavy="1" id="fa18-hook">
          ARREST HOOK
          <span class="btn-sub" id="fa18-hook-v">UP</span>
        </button>
        <button class="ck-btn fa18-dash-btn" data-panel="generic" data-ctrl="CANOPY" data-heavy="1" id="fa18-canopy">
          CANOPY
          <span class="btn-sub" id="fa18-canopy-v">CLOSED</span>
        </button>
        <button class="ck-btn fa18-dash-btn" data-ctrl="ECM_MODE" id="fa18-ecm">
          ECM DISP
          <span class="btn-sub" id="fa18-ecm-v">OFF</span>
        </button>
      </aside>
    </div>
  `;

  let lastState = {
    flaps: "AUTO",
    adf: "OFF",
    master_arm: "SAFE",
    gear: "DOWN",
    hook: "UP",
    ldg_taxi: "OFF",
    ecm_mode: "OFF",
  };

  container.addEventListener("pointerdown", (ev) => {
    const btn = ev.target.closest("[data-ctrl]");
    if (!btn) return;
    ev.preventDefault();
    const ctrl = btn.dataset.ctrl;
    const panel = btn.dataset.panel || "fa18c";
    const heavy = btn.dataset.heavy === "1";

    if (panel === "generic" && ctrl === "CANOPY") {
      sendCmd("generic", "CANOPY", null, true);
      return;
    }

    let targetVal = null;
    if (ctrl === "FLAPS") {
      const seq = ["AUTO", "HALF", "FULL"];
      const idx = seq.indexOf(lastState.flaps);
      targetVal = seq[((idx === -1 ? 0 : idx) + 1) % seq.length];
    } else if (ctrl === "UFC_ADF") {
      const seq = ["OFF", "1", "2"];
      const idx = seq.indexOf(lastState.adf);
      targetVal = seq[((idx === -1 ? 0 : idx) + 1) % seq.length];
    } else if (ctrl === "MASTER_ARM") {
      targetVal = lastState.master_arm === "ARM" ? "SAFE" : "ARM";
    } else if (ctrl === "GEAR") {
      targetVal = lastState.gear === "DOWN" ? "UP" : "DOWN";
    } else if (ctrl === "HOOK") {
      targetVal = lastState.hook === "UP" ? "DOWN" : "UP";
    } else if (ctrl === "LDG_TAXI") {
      targetVal = lastState.ldg_taxi === "ON" ? "OFF" : "ON";
    } else if (ctrl === "ECM_MODE") {
      const seq = ["OFF", "STBY", "BIT", "REC", "XMIT"];
      const idx = seq.indexOf(lastState.ecm_mode);
      targetVal = seq[((idx === -1 ? 0 : idx) + 1) % seq.length];
    }
    sendCmd(panel, ctrl, targetVal, heavy);
  });

  return {
    render(state, genericState) {
      lastState = state || lastState;
      container.querySelector("#ufc-mode-badge").textContent = `MODE: ${state.mode} ${state.powered ? "" : "(OFF)"}`;
      container.querySelector("#ufc-sp-1").textContent = state.scratchpad_str1 ?? "";
      container.querySelector("#ufc-sp-2").textContent = state.scratchpad_str2 ?? "";
      container.querySelector("#ufc-sp-num").textContent = state.scratchpad_num ?? "";
      for (let i = 0; i < 5; i++) {
        container.querySelector(`#ufc-cue-${i + 1}`).textContent = state.cues?.[i] ?? "";
        container.querySelector(`#ufc-opt-${i + 1}`).textContent = state.options?.[i] ?? "";
      }
      container.querySelector("#ufc-comm1").textContent = state.comm1 ?? "";
      container.querySelector("#ufc-comm2").textContent = state.comm2 ?? "";
      container.querySelector("#ufc-adf-val").textContent = state.adf ?? "OFF";

      container.querySelectorAll("[data-func]").forEach((btn) => {
        btn.classList.toggle("lit", btn.dataset.func === state.mode);
      });
      const onoffBtn = container.querySelector("#ufc-onoff-btn");
      const toggleable = state.mode !== "A/P";
      onoffBtn.classList.toggle("lit", toggleable && Boolean(state.powered));
      onoffBtn.classList.toggle("subsys-off", toggleable && !state.powered);
      onoffBtn.classList.toggle("amber", !toggleable || Boolean(state.powered));
      container.querySelector("#ufc-emcon-btn").classList.toggle("amber", Boolean(state.emcon));
      container.querySelector("#ufc-ip-btn").classList.toggle("lit", Boolean(state.ip));

      if (state.master_arm) {
        container.querySelector("#fa18-marm-v").textContent = state.master_arm;
        container.querySelector("#fa18-marm").classList.toggle("danger", state.master_arm === "ARM");
      }
      container.querySelector("#fa18-aa").classList.toggle("lit", state.master_mode === "A/A");
      container.querySelector("#fa18-ag").classList.toggle("lit", state.master_mode === "A/G");
      if (state.gear) {
        container.querySelector("#fa18-gear-v").textContent = state.gear;
        container.querySelector("#fa18-gear").classList.toggle("lit", state.gear === "DOWN");
      }
      if (state.hook) {
        container.querySelector("#fa18-hook-v").textContent = state.hook;
        container.querySelector("#fa18-hook").classList.toggle("amber", state.hook === "DOWN");
      }
      if (state.flaps) {
        container.querySelector("#fa18-flaps-v").textContent = state.flaps;
        container.querySelector("#fa18-flaps").classList.toggle("amber", state.flaps !== "AUTO");
      }
      if (state.e_brake) {
        container.querySelector("#fa18-ebrake-v").textContent = state.e_brake;
        container.querySelector("#fa18-ebrake").classList.toggle("amber", state.e_brake !== "REL");
      }
      if (state.ldg_taxi) {
        container.querySelector("#fa18-ldg-taxi-v").textContent = state.ldg_taxi;
        container.querySelector("#fa18-ldg-taxi").classList.toggle("lit", state.ldg_taxi === "ON");
      }
      if (state.ecm_mode) {
        container.querySelector("#fa18-ecm-v").textContent = state.ecm_mode;
        container.querySelector("#fa18-ecm").classList.toggle("lit", state.ecm_mode === "XMIT" || state.ecm_mode === "REC");
        container.querySelector("#fa18-ecm").classList.toggle("amber", state.ecm_mode === "STBY" || state.ecm_mode === "BIT");
      }
      const canopyState = genericState?.switches?.canopy;
      if (canopyState) {
        container.querySelector("#fa18-canopy-v").textContent = canopyState;
        container.querySelector("#fa18-canopy").classList.toggle("amber", canopyState !== "CLOSED");
      }
      const al = state.alerts || {};
      container.querySelector("#fa18-al-mc").classList.toggle("amber-on", Boolean(al.master_caution));
      container.querySelector("#fa18-al-fl").classList.toggle("red-on", Boolean(al.fire_l));
      container.querySelector("#fa18-al-fr").classList.toggle("red-on", Boolean(al.fire_r));
      container.querySelector("#fa18-al-bingo").classList.toggle("amber-on", Boolean(al.bingo));
      container.querySelector("#fa18-al-fcs").classList.toggle("amber-on", Boolean(al.fcs));
    },
  };
}
