export function createA10CPanel(container, sendCmd) {
  container.innerHTML = `
    <div class="cockpit-3col-deck">
      <aside class="bezel-frame cockpit-side-dash" aria-label="A-10C Left Dash">
        <div class="dash-col-title">AHCP / ARM</div>
        <button class="ck-btn amber dash-btn" data-ctrl="UFC_MASTER_CAUTION" id="a10-mc-btn">MASTER CAUT<span class="btn-sub">RESET</span></button>
        <button class="ck-btn dash-btn" data-ctrl="AHCP_MASTER_ARM" data-heavy="1" id="a10-marm">MASTER ARM<span class="btn-sub" id="a10-marm-v">SAFE</span></button>
        <button class="ck-btn dash-btn" data-ctrl="AHCP_GUNPAC" data-heavy="1" id="a10-gun">GUN / PAC<span class="btn-sub" id="a10-gun-v">SAFE</span></button>
        <button class="ck-btn dash-btn" data-ctrl="AHCP_LASER_ARM" data-heavy="1" id="a10-laser">LASER ARM<span class="btn-sub" id="a10-laser-v">SAFE</span></button>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="AHCP_TGP" id="a10-tgp">TGP<span class="btn-sub" id="a10-tgp-v">OFF</span></button>
          <button class="ck-btn" data-ctrl="AHCP_IFFCC" id="a10-iffcc">IFFCC<span class="btn-sub" id="a10-iffcc-v">ON</span></button>
        </div>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="AHCP_CICU" id="a10-cicu">CICU<span class="btn-sub" id="a10-cicu-v">ON</span></button>
          <button class="ck-btn" data-ctrl="AHCP_JTRS" id="a10-jtrs">JTRS<span class="btn-sub" id="a10-jtrs-v">ON</span></button>
        </div>
      </aside>

      <div class="bezel-frame cockpit-center-deck">
        <div class="panel-header compact-head">
          <span class="panel-title">A-10C II — UFC</span>
          <div class="combat-alerts fa18-head-alerts">
            <span class="alert-pill" id="a10-al-mw">MSTR WARN</span>
            <span class="alert-pill" id="a10-al-gun">GUN UNSAFE</span>
            <span class="alert-pill" id="a10-al-hyd">HYD</span>
            <span class="alert-pill" id="a10-al-fire">FIRE</span>
          </div>
          <span class="panel-subtitle" id="a10-mode-badge">STEERPOINT 01 — NAV</span>
        </div>

        <div class="crt-display ufc-scratchpad compact-sp" id="a10-sp">SP01 NAV</div>

        <div class="ac-ufc-body compact-ufc-body">
          <div class="ufc-keypad">
            ${[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `<button class="ck-btn" data-ctrl="UFC_${n}">${n}</button>`).join("")}
            <button class="ck-btn amber" data-ctrl="UFC_CLR">CLR</button>
            <button class="ck-btn" data-ctrl="UFC_0">0</button>
            <button class="ck-btn lit" data-ctrl="UFC_ENT">ENT</button>
          </div>
          <div class="ac-rocker-col">
            <div class="dash-pair">
              <button class="ck-btn" data-ctrl="UFC_FUNC">FUNC</button>
              <button class="ck-btn" data-ctrl="UFC_LTR">LTR</button>
            </div>
            <div class="dash-pair">
              <button class="ck-btn" data-ctrl="UFC_MK">MK</button>
              <button class="ck-btn" data-ctrl="UFC_ALT">ALT</button>
            </div>
            <div class="dash-pair">
              <button class="ck-btn" data-ctrl="UFC_STEER_UP">STEER &#9650;</button>
              <button class="ck-btn" data-ctrl="UFC_STEER_DN">STEER &#9660;</button>
            </div>
            <div class="dash-pair">
              <button class="ck-btn" data-ctrl="UFC_DATA_UP">DATA &#9650;</button>
              <button class="ck-btn" data-ctrl="UFC_DATA_DN">DATA &#9660;</button>
            </div>
            <div class="dash-pair">
              <button class="ck-btn" data-ctrl="UFC_SEL_UP">SEL &#9650;</button>
              <button class="ck-btn" data-ctrl="UFC_SEL_DN">SEL &#9660;</button>
            </div>
          </div>
        </div>
      </div>

      <aside class="bezel-frame cockpit-side-dash" aria-label="A-10C Right Dash">
        <div class="dash-col-title">GEAR / CMSP</div>
        <button class="ck-btn dash-btn" data-ctrl="GEAR" data-heavy="1" id="a10-gear">LANDING GEAR<span class="btn-sub" id="a10-gear-v">DOWN</span></button>
        <button class="ck-btn dash-btn" data-ctrl="FLAPS" data-heavy="1" id="a10-flaps">FLAPS<span class="btn-sub" id="a10-flaps-v">UP</span></button>
        <button class="ck-btn dash-btn" data-ctrl="CMSP_MODE" id="a10-cmsp-mode">CMSP MODE<span class="btn-sub" id="a10-cmsp-mode-v">MAN</span></button>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="CMSP_PROG_DEC">PRG &minus;</button>
          <button class="ck-btn" data-ctrl="CMSP_PROG_INC">PRG +</button>
        </div>
        <button class="ck-btn amber dash-btn" data-ctrl="CMSP_DISPENSE" id="a10-cmsp-disp">DISPENSE<span class="btn-sub">CHAFF/FLARE</span></button>
      </aside>
    </div>
`;

  container.addEventListener("pointerdown", (ev) => {
    
    const btn = ev.target.closest("button[data-ctrl]");
    if (!btn) return;
    ev.preventDefault();
    sendCmd("a10c", btn.dataset.ctrl, null, btn.dataset.heavy === "1");
  });

  const $ = (id) => container.querySelector("#" + id);

  return {
    render(s) {
      if (!s) return;
      $("a10-mode-badge").textContent = `STEERPOINT ${String(s.steerpoint).padStart(2, "0")} — ${s.ufc_mode}`;
      $("a10-sp").textContent = s.ufc_scratchpad || "---";
      $("a10-mc-btn").classList.toggle("amber-lit", !!s.master_caution);

      const a = s.ahcp;
      $("a10-marm-v").textContent = a.master_arm;
      $("a10-marm").classList.toggle("danger", a.master_arm === "ARM");
      $("a10-marm").classList.toggle("amber", a.master_arm === "TRAIN");

      $("a10-gun-v").textContent = a.gun_pac;
      $("a10-gun").classList.toggle("danger", a.gun_pac === "ARM");
      $("a10-gun").classList.toggle("amber", a.gun_pac === "GUNARM");

      $("a10-laser-v").textContent = a.laser;
      $("a10-laser").classList.toggle("danger", a.laser === "ARM");
      $("a10-laser").classList.toggle("amber", a.laser === "TRAIN");

      $("a10-tgp-v").textContent = a.tgp;
      $("a10-tgp").classList.toggle("lit", a.tgp === "ON");
      $("a10-cicu-v").textContent = a.cicu;
      $("a10-cicu").classList.toggle("lit", a.cicu === "ON");
      $("a10-jtrs-v").textContent = a.jtrs;
      $("a10-jtrs").classList.toggle("lit", a.jtrs === "ON");
      $("a10-iffcc-v").textContent = a.iffcc;
      $("a10-iffcc").classList.toggle("lit", a.iffcc === "ON");

      $("a10-gear-v").textContent = s.gear;
      $("a10-gear").classList.toggle("lit", s.gear === "DOWN");
      $("a10-flaps-v").textContent = s.flaps;
      $("a10-flaps").classList.toggle("amber", s.flaps !== "UP");

      const c = s.cmsp;
      $("a10-cmsp-disp").textContent = `CH:${String(c.chaff).padStart(3,"0")}  FL:${String(c.flare).padStart(3,"0")}  PRG:${c.program}  ${c.mode}`;
      $("a10-cmsp-mode-v").textContent = c.mode;
      $("a10-cmsp-mode").classList.toggle("lit", c.mode !== "OFF");

      $("a10-al-mw").classList.toggle("red-on", !!s.alerts?.master_warn);
      $("a10-al-gun").classList.toggle("amber-on", !!s.alerts?.gun_unsafe);
      $("a10-al-hyd").classList.toggle("amber-on", !!s.alerts?.hyd);
      $("a10-al-fire").classList.toggle("red-on", !!s.alerts?.eng_fire);
    },
  };
}
