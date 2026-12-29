export function createAV8BPanel(container, sendCmd) {
  container.innerHTML = `
    <div class="cockpit-3col-deck">
      <aside class="bezel-frame cockpit-side-dash" aria-label="AV-8B Left Dash">
        <div class="dash-col-title">MASTER MODE</div>
        <button class="ck-btn dash-btn" data-ctrl="MASTER_ARM" data-heavy="1" id="av8b-marm">MASTER ARM<span class="btn-sub" id="av8b-marm-v">SAFE</span></button>
        <button class="ck-btn dash-btn" data-ctrl="MODE_NAV" id="av8b-m-NAV">NAV</button>
        <button class="ck-btn dash-btn" data-ctrl="MODE_VSTOL" id="av8b-m-VSTOL">V / STOL</button>
        <button class="ck-btn dash-btn" data-ctrl="MODE_AG" id="av8b-m-AG">A / G</button>
        <button class="ck-btn dash-btn" data-ctrl="H2O_MODE" data-heavy="1" id="av8b-h2o">H2O INJ<span class="btn-sub" id="av8b-h2o-v">OFF</span></button>
      </aside>

      <div class="bezel-frame cockpit-center-deck">
        <div class="panel-header compact-head">
          <span class="panel-title">AV-8B HARRIER — UFC &amp; ODU</span>
          <span class="panel-subtitle" id="av8b-badge">MODE: VSTOL | NOZZLE: 0&deg;</span>
        </div>

        <div class="crt-display ufc-scratchpad compact-sp" id="av8b-sp">74X</div>

        <div class="ac-ufc-body compact-ufc-body">
          <div class="ufc-keypad">
            ${[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `<button class="ck-btn" data-ctrl="UFC_${n}">${n}</button>`).join("")}
            <button class="ck-btn amber" data-ctrl="UFC_CLR">CLR</button>
            <button class="ck-btn" data-ctrl="UFC_0">0</button>
            <button class="ck-btn lit" data-ctrl="UFC_ENT">ENT</button>
          </div>
          <div class="ufc-options">
            ${[1, 2, 3, 4, 5].map((i) => `
              <div class="ufc-opt-row">
                <button class="ck-btn" data-ctrl="ODU_${i}">O${i}</button>
                <div class="crt-display ufc-opt-window">
                  <span class="ufc-cue" id="av8b-cue-${i}"></span>
                  <span id="av8b-opt-${i}"></span>
                </div>
              </div>
            `).join("")}
          </div>
        </div>

        <div class="btn-row-5 compact-row">
          ${["TMR", "TOO", "IFF", "TCN", "AWL", "WPN", "WOF", "BCN", "ALT", "EMCON"].map((f) =>
            `<button class="ck-btn" data-ctrl="UFC_${f}" id="av8b-f-${f}">${f}</button>`
          ).join("")}
        </div>

        <div class="ufc-bottom-row compact-bottom">
          <div class="ufc-comm-box">
            <button class="ck-btn" data-ctrl="COMM1_DEC">&minus;</button>
            <div class="crt-display ufc-comm-display" id="av8b-c1">C1:01</div>
            <button class="ck-btn" data-ctrl="COMM1_INC">+</button>
          </div>
          <button class="ck-btn amber" data-ctrl="UFC_ONOFF" id="av8b-onoff">ON/OFF</button>
          <div class="ufc-comm-box">
            <button class="ck-btn" data-ctrl="COMM2_DEC">&minus;</button>
            <div class="crt-display ufc-comm-display" id="av8b-c2">C2:04</div>
            <button class="ck-btn" data-ctrl="COMM2_INC">+</button>
          </div>
        </div>
      </div>

      <aside class="bezel-frame cockpit-side-dash" aria-label="AV-8B Right Dash">
        <div class="dash-col-title">V/STOL &amp; GEAR</div>
        <button class="ck-btn dash-btn" data-ctrl="GEAR" data-heavy="1" id="av8b-gear">LANDING GEAR<span class="btn-sub" id="av8b-gear-v">DOWN</span></button>
        <button class="ck-btn dash-btn" data-ctrl="FLAPS" data-heavy="1" id="av8b-flaps">FLAPS<span class="btn-sub" id="av8b-flaps-v">AUTO</span></button>
        <div class="crt-display compact-sp-sm" id="av8b-noz-disp">NOZ: 0&deg;</div>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="NOZZLE_SET" data-val="0" id="av8b-noz-0">0&deg;</button>
          <button class="ck-btn" data-ctrl="NOZZLE_SET" data-val="45" id="av8b-noz-45">45&deg;</button>
          <button class="ck-btn" data-ctrl="NOZZLE_SET" data-val="60" id="av8b-noz-60">60&deg;</button>
          <button class="ck-btn" data-ctrl="NOZZLE_SET" data-val="82" id="av8b-noz-82">82&deg;</button>
        </div>
        <button class="ck-btn dash-btn" data-ctrl="NOZZLE_SET" data-val="98" id="av8b-noz-98">98&deg; BRAKE</button>
      </aside>
    </div>
`;

  container.addEventListener("pointerdown", (ev) => {
    
    const btn = ev.target.closest("button[data-ctrl]");
    if (!btn) return;
    ev.preventDefault();
    sendCmd("av8b", btn.dataset.ctrl, btn.dataset.val ?? null, btn.dataset.heavy === "1");
  });

  const $ = (id) => container.querySelector("#" + id);

  return {
    render(s) {
      if (!s) return;
      $("av8b-badge").textContent = `MODE: ${s.master_mode} | NOZZLE: ${s.nozzle}° | UFC: ${s.mode}`;
      $("av8b-sp").textContent = s.scratchpad || "---";
      for (let i = 0; i < 5; i++) {
        $("av8b-opt-" + (i + 1)).textContent = s.odu_options?.[i] || "";
        $("av8b-cue-" + (i + 1)).textContent = s.odu_cues?.[i] || "";
      }
      ["TMR","TOO","IFF","TCN","AWL","WPN","WOF","BCN","ALT"].forEach(f => {
        $("av8b-f-" + f)?.classList.toggle("lit", s.mode === f);
      });
      $("av8b-f-EMCON").classList.toggle("amber", !!s.emcon);
      $("av8b-onoff").classList.toggle("lit", !!s.powered);

      $("av8b-c1").textContent = `C1:${String(s.comm1).padStart(2, "0")}`;
      $("av8b-c2").textContent = `C2:${String(s.comm2).padStart(2, "0")}`;

      $("av8b-marm-v").textContent = s.master_arm;
      $("av8b-marm").classList.toggle("danger", s.master_arm === "ARM");
      $("av8b-m-NAV").classList.toggle("lit", s.master_mode === "NAV");
      $("av8b-m-VSTOL").classList.toggle("lit", s.master_mode === "VSTOL");
      $("av8b-m-AG").classList.toggle("lit", s.master_mode === "A/G");

      $("av8b-h2o-v").textContent = `${s.h2o_mode} (${s.h2o_lbs}lb)`;
      $("av8b-h2o").classList.toggle("lit", s.h2o_mode !== "OFF");
      $("av8b-flaps-v").textContent = s.flaps;
      $("av8b-flaps").classList.toggle("amber", s.flaps === "STOL");
      $("av8b-gear-v").textContent = s.gear;
      $("av8b-gear").classList.toggle("lit", s.gear === "DOWN");

      $("av8b-noz-disp").textContent = `NOZZLE: ${s.nozzle}°`;
      [0, 45, 60, 82, 98].forEach(deg => {
        $("av8b-noz-" + deg)?.classList.toggle("lit", Number(s.nozzle) === deg);
      });
    },
  };
}
