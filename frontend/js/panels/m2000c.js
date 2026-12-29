export function createM2000CPanel(container, sendCmd) {
  const pcnModes = ["TR/VS", "D/RLT", "CP/PD", "ALT", "L/G", "RD/TD"];
  const pcaTop = ["TAS", "RS", "POL", "APP", "OBL"];
  const pcaWpn = ["CAN", "MAG", "530", "BL1", "RP"];

  container.innerHTML = `
    <div class="cockpit-3col-deck">
      <aside class="bezel-frame cockpit-side-dash" aria-label="M-2000C Left Dash">
        <div class="dash-col-title">PCA ARM</div>
        <button class="ck-btn dash-btn" data-ctrl="MASTER_ARM" data-heavy="1" id="m2k-marm">MASTER ARM<span class="btn-sub" id="m2k-marm-v">SAFE</span></button>
        <button class="ck-btn amber dash-btn" data-ctrl="PCA_SEL_JETT" data-heavy="1" id="m2k-sjett">SEL JETT<span class="btn-sub" id="m2k-sjett-v">OFF</span></button>
        <div class="dash-pair">
          ${pcaTop.map((t) => `<button class="ck-btn" data-ctrl="PCA_TOP" data-val="${t}" id="m2k-top-${t}">${t}</button>`).join("")}
        </div>
        <div class="dash-pair">
          ${pcaWpn.map((w) => `<button class="ck-btn" data-ctrl="PCA_WPN" data-val="${w}" id="m2k-wpn-${w}">${w}</button>`).join("")}
        </div>
      </aside>

      <div class="bezel-frame cockpit-center-deck">
        <div class="panel-header compact-head">
          <span class="panel-title">MIRAGE 2000C — PCN &amp; RADIOS</span>
          <span class="panel-subtitle" id="m2k-badge">PCN: L/G | WPN: MAG</span>
        </div>

        <div class="dash-pair compact-row">
          <div class="crt-display pcn-led compact-sp-sm" id="m2k-left">N 431245</div>
          <div class="crt-display pcn-led compact-sp-sm" id="m2k-right">E 0052310</div>
        </div>

        <div class="btn-row-3 compact-row">
          <button class="ck-btn" data-ctrl="PCN_PREP" id="m2k-prep">PREP<span class="btn-sub" id="m2k-prep-v">01</span></button>
          <button class="ck-btn" data-ctrl="PCN_DEST" id="m2k-dest">DEST<span class="btn-sub" id="m2k-dest-v">01</span></button>
          <button class="ck-btn" data-ctrl="PCN_MODE" id="m2k-mode-btn">PARAM<span class="btn-sub" id="m2k-mode-v">L/G</span></button>
        </div>

        <div class="btn-row-5 compact-row">
          ${pcnModes.map((m) => `<button class="ck-btn" data-ctrl="PCN_MODE" data-val="${m}" id="m2k-pm-${m.replace('/','')}">${m}</button>`).join("")}
        </div>

        <div class="ac-ufc-body compact-ufc-body">
          <div class="ufc-keypad">
            ${[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `<button class="ck-btn" data-ctrl="PCN_${n}">${n}</button>`).join("")}
            <button class="ck-btn amber" data-ctrl="PCN_EFF">EFF</button>
            <button class="ck-btn" data-ctrl="PCN_0">0</button>
            <button class="ck-btn lit" data-ctrl="PCN_INS" id="m2k-ins">INS</button>
          </div>
          <div class="ac-rocker-col">
            <button class="ck-btn" data-ctrl="PCN_VAL" id="m2k-val">VAL</button>
            <button class="ck-btn" data-ctrl="PCN_MRQ" id="m2k-mrq">MRQ</button>
            <button class="ck-btn" data-ctrl="PCN_REC">REC</button>
            <button class="ck-btn" data-ctrl="PCN_BAD" id="m2k-bad">BAD</button>
          </div>
        </div>

        <div class="dash-pair compact-bottom">
          <div class="ufc-comm-box">
            <button class="ck-btn" data-ctrl="VUHF_CH_DEC">&minus;</button>
            <div class="crt-display ufc-comm-display" id="m2k-vuhf">V/UHF CH1</div>
            <button class="ck-btn" data-ctrl="VUHF_CH_INC">+</button>
          </div>
          <div class="ufc-comm-box">
            <button class="ck-btn" data-ctrl="UHF_CH_DEC">&minus;</button>
            <div class="crt-display ufc-comm-display amber" id="m2k-uhf">UHF CH1</div>
            <button class="ck-btn" data-ctrl="UHF_CH_INC">+</button>
          </div>
        </div>
      </div>

      <aside class="bezel-frame cockpit-side-dash" aria-label="M-2000C Right Dash">
        <div class="dash-col-title">AUTOPILOT</div>
        <button class="ck-btn dash-btn" data-ctrl="AP_MASTER" id="m2k-ap-master">AP MSTR</button>
        <button class="ck-btn dash-btn" data-ctrl="AP_ALT" id="m2k-ap-alt">ALT HOLD</button>
        <button class="ck-btn dash-btn" data-ctrl="AP_AFF" id="m2k-ap-aff">AFF</button>
        <button class="ck-btn dash-btn" data-ctrl="AP_APP" id="m2k-ap-app">APP</button>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="LANDING_GEAR" data-heavy="1">GEAR<span class="btn-sub">TOGGLE</span></button>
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
    sendCmd("m2000c", btn.dataset.ctrl, btn.dataset.val ?? null, btn.dataset.heavy === "1");
  });

  const $ = (id) => container.querySelector("#" + id);

  return {
    render(s) {
      if (!s) return;
      const p = s.pcn;
      const a = s.pca;
      $("m2k-badge").textContent = `PCN: ${p.mode} | WPN: ${a.weapon}`;
      $("m2k-left").textContent = `${p.left_dir} ${p.left_disp}`;
      $("m2k-right").textContent = `${p.right_dir} ${p.right_disp}`;
      $("m2k-prep-v").textContent = String(p.prep).padStart(2, "0");
      $("m2k-dest-v").textContent = String(p.dest).padStart(2, "0");
      $("m2k-mode-v").textContent = p.mode;
      pcnModes.forEach(m => $("m2k-pm-" + m.replace("/", ""))?.classList.toggle("lit", p.mode === m));

      $("m2k-ins").classList.toggle("lit", !!p.ins_lit);
      $("m2k-val").classList.toggle("lit", !!p.val_lit);
      $("m2k-mrq").classList.toggle("amber", !!p.mrq_lit);
      $("m2k-bad").classList.toggle("amber", !!p.bad_lit);

      $("m2k-marm-v").textContent = a.master_arm;
      $("m2k-marm").classList.toggle("danger", a.master_arm === "ARM");
      $("m2k-sjett-v").textContent = a.sel_jett ? "ARMED" : "OFF";
      $("m2k-sjett").classList.toggle("danger", !!a.sel_jett);
      pcaTop.forEach(t => $("m2k-top-" + t)?.classList.toggle("lit", a.top_mode === t));
      pcaWpn.forEach(w => $("m2k-wpn-" + w)?.classList.toggle("lit", a.weapon === w));

      $("m2k-vuhf").textContent = `V/UHF CH${s.vuhf_ch} ${s.vuhf_freq}`;
      $("m2k-uhf").textContent = `UHF CH${s.uhf_ch} ${s.uhf_freq}`;

      $("m2k-ap-master").classList.toggle("lit", !!s.ap?.master);
      $("m2k-ap-alt").classList.toggle("lit", !!s.ap?.alt);
      $("m2k-ap-aff").classList.toggle("lit", !!s.ap?.aff);
      $("m2k-ap-app").classList.toggle("lit", !!s.ap?.app);
    },
  };
}
