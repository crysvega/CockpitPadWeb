export function createF16CICPPanel(container, sendCmd) {
  container.innerHTML = `
    <div class="cockpit-3col-deck">
      <aside class="bezel-frame cockpit-side-dash" aria-label="F-16C Left Dash">
        <div class="dash-col-title">LEFT DASH</div>
        <button class="ck-btn amber dash-btn" data-ctrl="ICP_WARN_RESET">WARN RESET<span class="btn-sub">MSTR CAUT</span></button>
        <button class="ck-btn dash-btn" data-ctrl="MASTER_ARM" data-heavy="1" id="f16-marm">MASTER ARM<span class="btn-sub" id="f16-marm-v">OFF</span></button>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="ICP_AA_MODE_BTN" id="icp-aa-btn">A-A</button>
          <button class="ck-btn" data-ctrl="ICP_AG_MODE_BTN" id="icp-ag-btn">A-G</button>
        </div>
        <button class="ck-btn dash-btn" data-ctrl="CAT_LIMITER" data-heavy="1" id="f16-cat">STORES<span class="btn-sub" id="f16-cat-v">CAT I</span></button>
        <button class="ck-btn dash-btn" data-ctrl="EXT_LIGHTS" id="f16-extlt">EXT LIGHTS<span class="btn-sub" id="f16-extlt-v">NORM</span></button>
      </aside>

      <div class="bezel-frame cockpit-center-deck">
        <div class="panel-header compact-head">
          <span class="panel-title">F-16C VIPER — DED &amp; ICP</span>
          <div class="ded-header-controls">
            <span class="panel-subtitle" id="f16-mode-badge">PAGE: CNI | MODE: NAV</span>
            <button class="ck-btn mini-btn" id="ded-color-btn" title="Switch DED Phosphor Green / Amber">PHOSPHOR: GREEN</button>
          </div>
        </div>

        <div class="ded-bezel compact-ded">
          <div class="ded-screen" id="ded-screen">
            <div class="ded-line" id="ded-l1"></div>
            <div class="ded-line" id="ded-l2"></div>
            <div class="ded-line" id="ded-l3"></div>
            <div class="ded-line" id="ded-l4"></div>
            <div class="ded-line" id="ded-l5"></div>
          </div>
        </div>

        <div class="icp-top-row compact-icp-top">
          <button class="ck-btn" data-ctrl="ICP_COM1_BTN" data-page="COM1">COM 1</button>
          <button class="ck-btn" data-ctrl="ICP_COM2_BTN" data-page="COM2">COM 2</button>
          <button class="ck-btn" data-ctrl="ICP_IFF_BTN" data-page="IFF">IFF</button>
          <button class="ck-btn" data-ctrl="ICP_LIST_BTN" data-page="LIST">LIST</button>
          <button class="ck-btn" data-ctrl="ICP_DRIFT_CO" id="icp-drift-btn">DRIFT C/O</button>
          <button class="ck-btn" data-ctrl="ICP_WX_BTN" id="icp-wx-btn">WX</button>
        </div>

        <div class="icp-body compact-icp-body">
          <div class="icp-keypad">
            <button class="ck-btn" data-ctrl="ICP_BTN_1">1<span class="btn-sub">T-ILS</span></button>
            <button class="ck-btn" data-ctrl="ICP_BTN_2">2<span class="btn-sub">ALOW</span></button>
            <button class="ck-btn" data-ctrl="ICP_BTN_3">3</button>
            <button class="ck-btn" data-ctrl="ICP_BTN_4">4<span class="btn-sub">STPT</span></button>
            <button class="ck-btn" data-ctrl="ICP_BTN_5">5<span class="btn-sub">CRUS</span></button>
            <button class="ck-btn" data-ctrl="ICP_BTN_6">6<span class="btn-sub">TIME</span></button>
            <button class="ck-btn" data-ctrl="ICP_BTN_7">7<span class="btn-sub">MARK</span></button>
            <button class="ck-btn" data-ctrl="ICP_BTN_8">8<span class="btn-sub">FIX</span></button>
            <button class="ck-btn" data-ctrl="ICP_BTN_9">9<span class="btn-sub">A-CAL</span></button>
            <button class="ck-btn amber" data-ctrl="ICP_RCL_BTN">RCL</button>
            <button class="ck-btn" data-ctrl="ICP_BTN_0">0<span class="btn-sub">M-SEL</span></button>
            <button class="ck-btn lit" data-ctrl="ICP_ENTR_BTN">ENTR</button>
          </div>

          <div class="icp-side-col">
            <div class="dcs-diamond">
              <div class="dcs-spacer"></div>
              <button class="ck-btn" data-ctrl="ICP_DCS_UP">&#9650;</button>
              <div class="dcs-spacer"></div>
              <button class="ck-btn" data-ctrl="ICP_DCS_RTN">RTN</button>
              <div class="dcs-center">DCS</div>
              <button class="ck-btn" data-ctrl="ICP_DCS_SEQ">SEQ</button>
              <div class="dcs-spacer"></div>
              <button class="ck-btn" data-ctrl="ICP_DCS_DN">&#9660;</button>
              <div class="dcs-spacer"></div>
            </div>
            <div class="dash-pair">
              <button class="ck-btn" data-ctrl="ICP_DED_INC">DED +</button>
              <button class="ck-btn" data-ctrl="ICP_DED_DEC">DED &minus;</button>
            </div>
          </div>
        </div>
      </div>

      <aside class="bezel-frame cockpit-side-dash" aria-label="F-16C Right Dash">
        <div class="dash-col-title">RIGHT DASH</div>
        <button class="ck-btn dash-btn" data-ctrl="GEAR" data-heavy="1" id="f16-gear">LANDING GEAR<span class="btn-sub" id="f16-gear-v">DOWN</span></button>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="FLAPS" data-heavy="1">ALT FLAPS<span class="btn-sub">TOGGLE</span></button>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="HOOK" data-heavy="1">ARREST HOOK<span class="btn-sub">TOGGLE</span></button>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="CANOPY" data-heavy="1">CANOPY<span class="btn-sub">OPEN/CLOSE</span></button>
        <button class="ck-btn dash-btn" data-ctrl="CMDS_MODE" id="f16-cmds-mode">CMDS MODE<span class="btn-sub" id="f16-cmds-mode-v">MAN</span></button>
        <button class="ck-btn amber dash-btn" data-ctrl="CMDS_DISPENSE" id="f16-cmds-disp">DISPENSE<span class="btn-sub" id="f16-cmds-cnt">CH:60 FL:60</span></button>
      </aside>
    </div>
`;

  container.addEventListener("pointerdown", (ev) => {
    if (ev.target.closest("#ded-color-btn")) {
      ev.preventDefault();
      sendCmd("f16c", "DED_COLOR", null, false);
      return;
    }
    const genBtn = ev.target.closest("button[data-panel='generic']");
    if (genBtn) {
      ev.preventDefault();
      sendCmd("generic", genBtn.dataset.ctrl, null, genBtn.dataset.heavy === "1");
      return;
    }
    const btn = ev.target.closest("button[data-ctrl]");
    if (!btn) return;
    ev.preventDefault();
    sendCmd("f16c", btn.dataset.ctrl, null, btn.dataset.heavy === "1");
  });

  const $ = (id) => container.querySelector("#" + id);

  return {
    render(state) {
      container.querySelector("#f16-mode-badge").textContent = `PAGE: ${state.page} | MODE: ${state.master_mode}`;
      const bezel = container.querySelector(".ded-bezel");
      const isAmber = state.ded_color === "amber";
      bezel.classList.toggle("amber", isAmber);
      container.querySelector("#ded-color-btn").textContent = isAmber ? "PHOSPHOR: AMBER" : "PHOSPHOR: GREEN";

      const lines = state.ded_lines || [];
      for (let i = 0; i < 5; i++) {
        container.querySelector(`#ded-l${i + 1}`).textContent = lines[i] ?? "";
      }

      container.querySelectorAll("[data-page]").forEach((btn) => {
        btn.classList.toggle("lit", btn.dataset.page === state.page);
      });
      container.querySelector("#icp-aa-btn").classList.toggle("lit", state.master_mode === "A-A");
      container.querySelector("#icp-ag-btn").classList.toggle("amber", state.master_mode === "A-G");
      container.querySelector("#icp-drift-btn").classList.toggle("amber", Boolean(state.drift_co));
      container.querySelector("#icp-wx-btn").classList.toggle("lit", Boolean(state.wx));

      if (state.master_arm) {
        container.querySelector("#f16-marm-v").textContent = state.master_arm;
        container.querySelector("#f16-marm").classList.toggle("danger", state.master_arm === "ARM");
        container.querySelector("#f16-marm").classList.toggle("amber", state.master_arm === "SIM");
      }
      if (state.cat_limiter) {
        container.querySelector("#f16-cat-v").textContent = state.cat_limiter;
        container.querySelector("#f16-cat").classList.toggle("amber", state.cat_limiter === "CAT III");
      }
      if (state.cmds) {
        container.querySelector("#f16-cmds-mode-v").textContent = state.cmds.mode;
        container.querySelector("#f16-cmds-mode").classList.toggle("lit", state.cmds.mode !== "OFF");
        container.querySelector("#f16-cmds-cnt").textContent = `CH:${state.cmds.chaff} FL:${state.cmds.flare}`;
      }
      if (state.gear) {
        container.querySelector("#f16-gear-v").textContent = state.gear;
        container.querySelector("#f16-gear").classList.toggle("lit", state.gear === "DOWN");
      }
      if (state.ext_lights) {
        container.querySelector("#f16-extlt-v").textContent = state.ext_lights;
        container.querySelector("#f16-extlt").classList.toggle("lit", state.ext_lights !== "OFF");
      }
    },
  };
}
