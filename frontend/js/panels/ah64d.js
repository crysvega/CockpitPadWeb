export function createAH64DPanel(container, sendCmd) {
  const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("");
  container.innerHTML = `
    <div class="cockpit-3col-deck">
      <aside class="bezel-frame cockpit-side-dash" aria-label="AH-64D Left Dash">
        <div class="dash-col-title">ARM / WAS</div>
        <div class="dash-pair">
          <button class="ck-btn danger" data-ctrl="MASTER_WARN_RESET" id="ah64-mw">MSTR WARN</button>
          <button class="ck-btn amber" data-ctrl="MASTER_CAUT_RESET" id="ah64-mc">MSTR CAUT</button>
        </div>
        <button class="ck-btn dash-btn" data-ctrl="MASTER_ARM" data-heavy="1" id="ah64-marm">MASTER ARM<span class="btn-sub" id="ah64-marm-v">SAFE</span></button>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="WAS_NONE" id="ah64-was-NONE">SAFE</button>
          <button class="ck-btn" data-ctrl="WAS_GUN" id="ah64-was-GUN">GUN</button>
        </div>
        <div class="dash-pair">
          <button class="ck-btn" data-ctrl="WAS_RKT" id="ah64-was-RKT">RKT</button>
          <button class="ck-btn" data-ctrl="WAS_MSL" id="ah64-was-MSL">MSL</button>
        </div>
      </aside>

      <div class="bezel-frame cockpit-center-deck">
        <div class="panel-header compact-head">
          <span class="panel-title">AH-64D APACHE — EUFD &amp; KU</span>
          <span class="panel-subtitle" id="ah64-badge">WAS: NONE | ARM: SAFE</span>
        </div>

        <div class="crt-display compact-eufd" id="ah64-eufd"></div>
        <div class="crt-display compact-sp" id="ah64-ku-sp">KU READY</div>

        <div class="ku-grid compact-ku">
          ${"ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("").map((ch) => `<button class="ck-btn ku-key" data-ctrl="KU_${ch}">${ch}</button>`).join("")}
          <button class="ck-btn ku-key" data-ctrl="KU_SPC">SPC</button>
          <button class="ck-btn ku-key" data-ctrl="KU_SLASH">/</button>
          ${[1, 2, 3, 4, 5, 6, 7, 8, 9, 0].map((n) => `<button class="ck-btn ku-key" data-ctrl="KU_${n}">${n}</button>`).join("")}
          <button class="ck-btn ku-key" data-ctrl="KU_DOT">.</button>
          <button class="ck-btn ku-key" data-ctrl="KU_PLUS">+</button>
          <button class="ck-btn ku-key" data-ctrl="KU_MINUS">&minus;</button>
          <button class="ck-btn ku-key" data-ctrl="KU_MUL">*</button>
          <button class="ck-btn ku-key" data-ctrl="KU_DIV">&divide;</button>
          <button class="ck-btn amber ku-key" data-ctrl="KU_CLR">CLR</button>
          <button class="ck-btn ku-key" data-ctrl="KU_BKS">BKS</button>
          <button class="ck-btn lit ku-key" data-ctrl="KU_ENTER">ENT</button>
        </div>
      </div>

      <aside class="bezel-frame cockpit-side-dash" aria-label="AH-64D Right Dash">
        <div class="dash-col-title">CMWS / DOOR</div>
        <button class="ck-btn amber dash-btn" data-ctrl="CHAFF_DISP" id="ah64-chaff">CHAFF<span class="btn-sub" id="ah64-chaff-v">30</span></button>
        <button class="ck-btn amber dash-btn" data-ctrl="FLARE_DISP" id="ah64-flare">FLARE<span class="btn-sub" id="ah64-flare-v">30</span></button>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="CANOPY" data-heavy="1">CANOPY DOOR<span class="btn-sub">OPEN/CLOSE</span></button>
        <button class="ck-btn dash-btn" data-panel="generic" data-ctrl="EXT_LIGHTS">EXT LIGHTS<span class="btn-sub">CYCLE</span></button>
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
    sendCmd("ah64d", btn.dataset.ctrl, null, btn.dataset.heavy === "1");
  });

  const $ = (id) => container.querySelector("#" + id);

  return {
    render(s) {
      if (!s) return;
      $("ah64-badge").textContent = `WAS: ${s.was} | ARM: ${s.master_arm}`;
      $("ah64-ku-sp").textContent = s.ku_scratchpad || "_";

      const e = s.eufd;
      const lines = [
        ...e.radios.map(r => `${r.id.padEnd(4)} ${r.freq.padEnd(8)} ${r.net}`),
        `-------------------------------`,
        `FUEL INT:${e.fuel_int}  TOT:${e.fuel_total} LB`,
        `XPNDR: ${e.transponder}`,
        `WARN: ${e.warnings.length ? e.warnings.join(", ") : "NONE"}`,
        `CAUT: ${e.cautions.length ? e.cautions.join(", ") : "NONE"}`,
        `ADV : ${e.advisories.length ? e.advisories.join(" | ") : "NONE"}`,
      ];
      $("ah64-eufd").textContent = lines.join("\n");

      $("ah64-marm-v").textContent = s.master_arm;
      $("ah64-marm").classList.toggle("danger", s.master_arm === "ARM");
      $("ah64-mw").classList.toggle("danger", !!s.master_warn);
      $("ah64-mc").classList.toggle("amber", !!s.master_caut);

      ["NONE", "GUN", "RKT", "MSL"].forEach(w => {
        $("ah64-was-" + w)?.classList.toggle("lit", s.was === w);
      });

      $("ah64-chaff-v").textContent = String(s.chaff);
      $("ah64-flare-v").textContent = String(s.flare);
    },
  };
}
