export function createKa50Panel(container, sendCmd) {
  const pviFuncs = [
    ["WPT", "PVI_WPT"], ["FIXPNT", "PVI_FIXPNT"], ["AIRFLD", "PVI_AIRFLD"], ["TGT", "PVI_TGT"],
    ["SELF", "PVI_SELF"], ["DTA/DH", "PVI_DTA"], ["WIND", "PVI_WIND"], ["THEAD", "PVI_THEAD"],
  ];

  container.innerHTML = `
    <div class="cockpit-3col-deck">
      <aside class="bezel-frame cockpit-side-dash" aria-label="Ka-50 Left Dash">
        <div class="dash-col-title">WEAPONS</div>
        <button class="ck-btn dash-btn" data-ctrl="MASTER_ARM" data-heavy="1" id="ka50-marm">MASTER ARM<span class="btn-sub" id="ka50-marm-v">SAFE</span></button>
        <button class="ck-btn dash-btn" data-ctrl="LASER" data-heavy="1" id="ka50-laser">LASER<span class="btn-sub" id="ka50-laser-v">STBY</span></button>
        <button class="ck-btn dash-btn" data-ctrl="WPN_STATION" id="ka50-stn">STATION<span class="btn-sub" id="ka50-stn-v">OUT</span></button>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="CANNON_AMMO" id="ka50-ammo">AMMO<span class="btn-sub" id="ka50-ammo-v">HE</span></button>
          <button class="ck-btn" data-ctrl="CANNON_RATE" id="ka50-rate">ROF<span class="btn-sub" id="ka50-rate-v">HIGH</span></button>
        </div>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="AUTO_TURN" id="ka50-aturn">TURN</button>
          <button class="ck-btn" data-ctrl="HMS" id="ka50-hms">HMS</button>
        </div>
        <button class="ck-btn amber dash-btn" data-ctrl="SHKVAL_RESET">SHKVAL RST</button>
      </aside>

      <div class="bezel-frame cockpit-center-deck">
        <div class="panel-header compact-head">
          <span class="panel-title">KA-50 BLACK SHARK III — PVI-800</span>
          <span class="panel-subtitle" id="ka50-badge">PVI: WPT | ARM: SAFE</span>
        </div>

        <div class="dash-pair compact-row">
          <div class="crt-display pvi-row compact-sp-sm"><span id="ka50-top">43125</span><span class="pvi-idx" id="ka50-top-i">1</span></div>
          <div class="crt-display pvi-row compact-sp-sm"><span id="ka50-bot">04132</span><span class="pvi-idx" id="ka50-bot-i">2</span></div>
        </div>

        <div class="ac-ufc-body compact-ufc-body">
          <div class="ufc-keypad">
            ${[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `<button class="ck-btn" data-ctrl="PVI_${n}">${n}</button>`).join("")}
            <button class="ck-btn amber" data-ctrl="PVI_RESET">RESET</button>
            <button class="ck-btn" data-ctrl="PVI_0">0</button>
            <button class="ck-btn lit" data-ctrl="PVI_ENTER">ENTER</button>
          </div>
          <div class="ac-rocker-col">
            ${pviFuncs.map(([lbl, ctrl]) => `<button class="ck-btn" data-ctrl="${ctrl}" id="ka50-f-${ctrl}">${lbl}</button>`).join("")}
          </div>
        </div>
      </div>

      <aside class="bezel-frame cockpit-side-dash" aria-label="Ka-50 Right Dash">
        <div class="dash-col-title">AUTOPILOT</div>
        <div class="dash-pair">
          <button class="ck-btn ka-ap-btn" data-ctrl="AP_BANK" id="ka50-ap-bank">BANK</button>
          <button class="ck-btn ka-ap-btn" data-ctrl="AP_PITCH" id="ka50-ap-pitch">PITCH</button>
        </div>
        <div class="dash-pair">
          <button class="ck-btn ka-ap-btn" data-ctrl="AP_HDG" id="ka50-ap-hdg">HDG</button>
          <button class="ck-btn ka-ap-btn" data-ctrl="AP_ALT" id="ka50-ap-alt">ALT</button>
        </div>
        <button class="ck-btn ka-ap-btn dash-btn" data-ctrl="AP_FD" id="ka50-ap-fd">FLIGHT DIR</button>
        <div class="dash-pair">
          <button class="ck-btn ka-ap-btn" data-ctrl="AP_HOVER" id="ka50-ap-hover">HOVER</button>
          <button class="ck-btn ka-ap-btn" data-ctrl="AP_ROUTE" id="ka50-ap-route">ROUTE</button>
        </div>
        <button class="ck-btn danger dash-btn" data-ctrl="FLARE_DISP" data-heavy="1" id="ka50-flare">FLARE<span class="btn-sub" id="ka50-flare-v">128</span></button>
      </aside>
    </div>
`;

  container.addEventListener("pointerdown", (ev) => {
    
    const btn = ev.target.closest("button[data-ctrl]");
    if (!btn) return;
    ev.preventDefault();
    sendCmd("ka50", btn.dataset.ctrl, null, btn.dataset.heavy === "1");
  });

  const $ = (id) => container.querySelector("#" + id);

  return {
    render(s) {
      if (!s) return;
      const p = s.pvi;
      const w = s.weapons;
      $("ka50-badge").textContent = `PVI: ${p.mode} | ARM: ${w.master_arm}`;
      $("ka50-top").textContent = p.top_disp;
      $("ka50-bot").textContent = p.bot_disp;
      $("ka50-top-i").textContent = p.top_idx;
      $("ka50-bot-i").textContent = p.bot_idx;

      pviFuncs.forEach(([, ctrl]) => {
        $("ka50-f-" + ctrl)?.classList.toggle("lit", p.mode === ctrl.slice(4));
      });

      $("ka50-marm-v").textContent = w.master_arm;
      $("ka50-marm").classList.toggle("danger", w.master_arm === "ARM");
      $("ka50-laser-v").textContent = w.laser;
      $("ka50-laser").classList.toggle("lit", w.laser === "ON");
      $("ka50-stn-v").textContent = w.station;
      $("ka50-ammo-v").textContent = w.cannon_ammo;
      $("ka50-rate-v").textContent = w.cannon_rate;
      $("ka50-aturn").classList.toggle("lit", !!w.auto_turn);
      $("ka50-hms").classList.toggle("lit", !!w.hms);
      $("ka50-flare-v").textContent = String(w.flare);

      ["bank", "pitch", "hdg", "alt", "fd", "hover", "route"].forEach(k => {
        $("ka50-ap-" + k)?.classList.toggle("blue-lit", !!s.ap?.[k]);
      });
    },
  };
}
