export function createF15EPanel(container, sendCmd) {
  container.innerHTML = `
    <div class="cockpit-3col-deck">
      <aside class="bezel-frame cockpit-side-dash" aria-label="F-15E Left Dash">
        <div class="dash-col-title">MASTER MODE</div>
        <button class="ck-btn dash-btn" data-ctrl="MASTER_ARM" data-heavy="1" id="f15e-marm">MASTER ARM<span class="btn-sub" id="f15e-marm-v">SAFE</span></button>
        <button class="ck-btn dash-btn" data-ctrl="MODE_AA" id="f15e-aa">A / A</button>
        <button class="ck-btn dash-btn" data-ctrl="MODE_AG" id="f15e-ag">A / G</button>
        <button class="ck-btn dash-btn" data-ctrl="MODE_NAV" id="f15e-nav">NAV</button>
        <div class="ufc-comm-box compact-side-comm">
          <button class="ck-btn" data-ctrl="COMM1_DEC">&minus;</button>
          <div><div class="switch-label">COM 1</div><div class="crt-display ufc-comm-display" id="f15e-c1">1</div></div>
          <button class="ck-btn" data-ctrl="COMM1_INC">+</button>
        </div>
      </aside>

      <div class="bezel-frame cockpit-center-deck">
        <div class="panel-header compact-head">
          <span class="panel-title">F-15E STRIKE EAGLE — UFC</span>
          <span class="panel-subtitle" id="f15e-badge">MODE: NAV | MENU</span>
        </div>

        <div class="f15e-ufc-frame compact-f15e">
          <div class="f15e-pb-col">
            ${[1, 2, 3, 4, 5].map((i) => `<button class="ck-btn" data-ctrl="UFC_PB${i}">PB${i}</button>`).join("")}
          </div>
          <div class="crt-display f15e-screen" id="f15e-screen"></div>
          <div class="f15e-pb-col">
            ${[6, 7, 8, 9, 10].map((i) => `<button class="ck-btn" data-ctrl="UFC_PB${i}">PB${i}</button>`).join("")}
          </div>
        </div>

        <div class="ufc-funcs compact-funcs">
          <button class="ck-btn" data-ctrl="UFC_MENU">MENU</button>
          <button class="ck-btn" data-ctrl="UFC_AP" id="f15e-ap">A/P</button>
          <button class="ck-btn" data-ctrl="UFC_GREC" id="f15e-grec">GREC</button>
          <button class="ck-btn" data-ctrl="UFC_EMIS" id="f15e-emis">EMIS</button>
          <button class="ck-btn" data-ctrl="UFC_MARK">MARK</button>
          <button class="ck-btn" data-ctrl="UFC_IP">IP</button>
          <button class="ck-btn" data-ctrl="UFC_SHF" id="f15e-shf">SHF</button>
        </div>

        <div class="ufc-keypad compact-kp-6">
          ${[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `<button class="ck-btn" data-ctrl="UFC_${n}">${n}</button>`).join("")}
          <button class="ck-btn amber" data-ctrl="UFC_CLR">CLR</button>
          <button class="ck-btn" data-ctrl="UFC_0">0</button>
          <button class="ck-btn lit" data-ctrl="UFC_MENU">ENT</button>
        </div>
      </div>

      <aside class="bezel-frame cockpit-side-dash" aria-label="F-15E Right Dash">
        <div class="dash-col-title">GEAR / COM 2</div>
        <button class="ck-btn dash-btn" data-ctrl="GEAR" data-heavy="1" id="f15e-gear">LANDING GEAR<span class="btn-sub" id="f15e-gear-v">DOWN</span></button>
        <button class="ck-btn dash-btn" data-ctrl="FLAPS" data-heavy="1" id="f15e-flaps">FLAPS<span class="btn-sub" id="f15e-flaps-v">UP</span></button>
        <button class="ck-btn dash-btn" data-ctrl="AIRBRAKE" data-heavy="1" id="f15e-ab">AIRBRAKE<span class="btn-sub" id="f15e-ab-v">IN</span></button>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="CANOPY" data-heavy="1">CANOPY<span class="btn-sub">OPEN/CLOSE</span></button>
        <div class="ufc-comm-box compact-side-comm">
          <button class="ck-btn" data-ctrl="COMM2_DEC">&minus;</button>
          <div><div class="switch-label">COM 2</div><div class="crt-display ufc-comm-display" id="f15e-c2">1</div></div>
          <button class="ck-btn" data-ctrl="COMM2_INC">+</button>
        </div>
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
    sendCmd("f15e", btn.dataset.ctrl, null, btn.dataset.heavy === "1");
  });

  const $ = (id) => container.querySelector("#" + id);

  return {
    render(s) {
      if (!s) return;
      $("f15e-badge").textContent = `MODE: ${s.master_mode} | MENU: ${s.menu}`;
      $("f15e-screen").textContent = (s.lines || []).join("\n");
      $("f15e-ap").classList.toggle("lit", !!s.ap);
      $("f15e-grec").classList.toggle("lit", !!s.grec);
      $("f15e-emis").classList.toggle("amber", !!s.emis);
      $("f15e-shf").classList.toggle("amber", !!s.shift);

      $("f15e-marm-v").textContent = s.master_arm;
      $("f15e-marm").classList.toggle("danger", s.master_arm === "ARM");
      $("f15e-aa").classList.toggle("lit", s.master_mode === "A/A");
      $("f15e-ag").classList.toggle("lit", s.master_mode === "A/G");
      $("f15e-nav").classList.toggle("lit", s.master_mode === "NAV");

      $("f15e-c1").textContent = `C1 CH ${String(s.comm1).padStart(2, "0")}`;
      $("f15e-c2").textContent = `C2 CH ${String(s.comm2).padStart(2, "0")}`;
      $("f15e-gear-v").textContent = s.gear;
      $("f15e-gear").classList.toggle("lit", s.gear === "DOWN");
      $("f15e-flaps-v").textContent = s.flaps;
      $("f15e-flaps").classList.toggle("amber", s.flaps === "DOWN");
      $("f15e-ab-v").textContent = s.airbrake;
      $("f15e-ab").classList.toggle("amber", s.airbrake === "OUT");
    },
  };
}
