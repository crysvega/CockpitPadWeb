const VOLUME_SEND_INTERVAL_MS = 50;
const RELEASE_GRACE_MS = 600;

export function createRadiosPanel(container, sendCmd) {
  function radioCardHtml(prefix, title, band, guardFreq) {
    return `
      <div class="radio-unit" id="unit-${prefix}">
        <div class="radio-header">
          <div>
            <div class="panel-title"><span id="${prefix}-title">${title}</span> <span class="panel-subtitle" id="${prefix}-band">(${band})</span></div>
            <div class="panel-subtitle" id="${prefix}-label">CH 1 — TOWER</div>
          </div>
          <div class="radio-badges">
            <span class="badge" id="${prefix}-rx">RX</span>
            <span class="badge" id="${prefix}-tx">TX</span>
            <span class="badge" id="${prefix}-guard">GRD ${guardFreq}</span>
          </div>
        </div>

        <div class="radio-freqs">
          <div class="crt-display freq-box">
            <span class="freq-label">ACTIVE (MHz)</span>
            <span class="freq-val" id="${prefix}-active">251.000</span>
          </div>
          <button class="ck-btn lit" data-ctrl="${prefix.toUpperCase()}_SWAP" title="Swap Active &amp; Standby">&harr;<span class="btn-sub">SWAP</span></button>
          <div class="crt-display freq-box amber">
            <span class="freq-label">STANDBY (MHz)</span>
            <span class="freq-val" id="${prefix}-standby">270.100</span>
          </div>
        </div>

        <div class="radio-preset-row">
          <button class="ck-btn" data-ctrl="${prefix.toUpperCase()}_PRESET_DEC">&minus;</button>
          <select class="preset-select" id="${prefix}-preset-select" aria-label="${title} Preset Channel"></select>
          <button class="ck-btn" data-ctrl="${prefix.toUpperCase()}_PRESET_INC">+</button>
        </div>

        <div class="radio-controls-row">
          <button class="ck-btn" data-ctrl="${prefix.toUpperCase()}_MODE" id="${prefix}-mode-btn">MODE<span class="btn-sub" id="${prefix}-mode-val">TR+G</span></button>
          <button class="ck-btn" data-ctrl="${prefix.toUpperCase()}_SQL" id="${prefix}-sql-btn">SQL<span class="btn-sub" id="${prefix}-sql-val">ON</span></button>
          <button class="ck-btn danger" data-ctrl="${prefix.toUpperCase()}_PTT" id="${prefix}-ptt-btn">PTT<span class="btn-sub">TX TEST</span></button>
        </div>

        <div class="volume-row">
          <span>VOL</span>
          <input type="range" min="0" max="100" value="75" id="${prefix}-vol-slider" />
          <span id="${prefix}-vol-val">75%</span>
        </div>
      </div>
    `;
  }

  container.innerHTML = `
    <div class="bezel-frame">
      <div class="panel-header">
        <span class="panel-title">DUAL RADIO STACK — UHF / VHF COMMUNICATIONS</span>
        <span class="panel-subtitle" id="radios-ac-badge">20 PRESETS PER BAND + GUARD MONITOR</span>
      </div>
      <div class="radio-preset-tools">
        <button class="ck-btn" id="radio-sync-btn" type="button">SYNC PRESETS</button>
        <span class="radio-sync-status" id="radio-sync-status"></span>
        <select class="preset-select profile-select" id="radio-profile-select" aria-label="Server preset profile">
          <option value="">SERVER PROFILE…</option>
        </select>
        <input class="profile-name" id="radio-profile-name" maxlength="40" placeholder="Profile name" aria-label="Profile name" />
        <button class="ck-btn" id="radio-profile-save" type="button">SAVE</button>
        <button class="ck-btn" id="radio-profile-delete" type="button">DELETE</button>
        <button class="ck-btn" id="radio-profile-reset" type="button">RESET</button>
      </div>
      <div class="radios-grid">
        ${radioCardHtml("comm1", "COMM 1", "UHF", "243.000")}
        ${radioCardHtml("comm2", "COMM 2", "VHF", "121.500")}
      </div>
    </div>
  `;

  container.addEventListener("pointerdown", (ev) => {
    const btn = ev.target.closest("button[data-ctrl]");
    if (!btn) return;
    ev.preventDefault();
    sendCmd("radios", btn.dataset.ctrl, null, false);
  });

  // Per-unit interaction tracking so incoming state broadcasts never fight the user.
  const ui = {};

  ["comm1", "comm2"].forEach((prefix) => {
    const u = {
      volDragging: false,
      volGraceUntil: 0,
      volLastSent: null,
      volLastSentAt: 0,
      volTimer: null,
      selActive: false,
      selGraceUntil: 0,
    };
    ui[prefix] = u;

    const sel = container.querySelector(`#${prefix}-preset-select`);
    const markSelActive = () => {
      u.selActive = true;
    };
    sel.addEventListener("pointerdown", markSelActive);
    sel.addEventListener("touchstart", markSelActive, { passive: true });
    sel.addEventListener("mousedown", markSelActive);
    sel.addEventListener("focus", markSelActive);
    sel.addEventListener("blur", () => {
      u.selActive = false;
      u.selGraceUntil = Math.max(u.selGraceUntil, Date.now() + RELEASE_GRACE_MS);
    });
    sel.addEventListener("change", () => {
      const ch = Number(sel.value);
      u.selActive = false;
      u.selGraceUntil = Date.now() + RELEASE_GRACE_MS * 2;
      if (sel.value !== "MAN" && Number.isFinite(ch) && ch > 0) {
        sendCmd("radios", `${prefix.toUpperCase()}_PRESET_SELECT`, ch, false);
      }
    });

    const vol = container.querySelector(`#${prefix}-vol-slider`);
    const sendVol = (force) => {
      const v = Number(vol.value);
      if (!force && u.volLastSent === v) return;
      u.volLastSent = v;
      u.volLastSentAt = Date.now();
      sendCmd("radios", `${prefix.toUpperCase()}_VOL`, v, false);
    };
    const startDrag = () => {
      u.volDragging = true;
    };
    const endDrag = () => {
      if (!u.volDragging) return;
      u.volDragging = false;
      u.volGraceUntil = Date.now() + RELEASE_GRACE_MS;
      if (u.volTimer) {
        clearTimeout(u.volTimer);
        u.volTimer = null;
      }
      sendVol(true);
    };
    vol.addEventListener("pointerdown", startDrag);
    vol.addEventListener("touchstart", startDrag, { passive: true });
    vol.addEventListener("mousedown", startDrag);
    vol.addEventListener("pointerup", endDrag);
    vol.addEventListener("pointercancel", endDrag);
    vol.addEventListener("touchend", endDrag);
    vol.addEventListener("mouseup", endDrag);
    vol.addEventListener("input", () => {
      container.querySelector(`#${prefix}-vol-val`).textContent = `${vol.value}%`;
      u.volGraceUntil = Date.now() + RELEASE_GRACE_MS;
      // Light throttle while dragging; the final value is always sent on release/change.
      const elapsed = Date.now() - u.volLastSentAt;
      if (elapsed >= VOLUME_SEND_INTERVAL_MS) {
        sendVol(false);
      } else if (!u.volTimer) {
        u.volTimer = setTimeout(() => {
          u.volTimer = null;
          sendVol(false);
        }, VOLUME_SEND_INTERVAL_MS - elapsed);
      }
    });
    vol.addEventListener("change", () => {
      u.volDragging = false;
      u.volGraceUntil = Date.now() + RELEASE_GRACE_MS;
      if (u.volTimer) {
        clearTimeout(u.volTimer);
        u.volTimer = null;
      }
      sendVol(false);
    });
  });

  const presetSignatures = { comm1: "", comm2: "" };
  let syncRunning = false;
  let profileSignature = "";

  const syncBtn = container.querySelector("#radio-sync-btn");
  syncBtn.addEventListener("click", () => {
    if (syncRunning) sendCmd("radios", "STOP_SYNC", null, false);
    else sendCmd("radios", "SYNC_PRESETS", "both", false);
  });

  async function presetApi(path, options) {
    const res = await fetch(path, options);
    if (!res.ok) throw new Error(`preset request failed: ${res.status}`);
    return res.json();
  }
  const profileSelect = container.querySelector("#radio-profile-select");
  const profileName = container.querySelector("#radio-profile-name");
  profileSelect.addEventListener("change", () => {
    if (!profileSelect.value) return;
    presetApi("/api/radio-presets/load", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: profileSelect.value }),
    }).catch(() => {});
  });
  container.querySelector("#radio-profile-save").addEventListener("click", () => {
    const name = (profileName.value || profileSelect.value || "").trim();
    if (!name) {
      profileName.focus();
      return;
    }
    presetApi("/api/radio-presets", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    }).then(() => {
      profileName.value = "";
    }).catch(() => {});
  });
  container.querySelector("#radio-profile-delete").addEventListener("click", () => {
    const name = profileSelect.value;
    if (!name) return;
    presetApi(`/api/radio-presets/${encodeURIComponent(name)}`, { method: "DELETE" }).catch(() => {});
  });
  container.querySelector("#radio-profile-reset").addEventListener("click", () => {
    presetApi("/api/radio-presets/reset", { method: "POST" }).catch(() => {});
  });

  function renderUnit(prefix, unit, presets) {
    const isManual = String(unit.preset).toUpperCase() === "MAN";
    container.querySelector(`#${prefix}-label`).textContent = isManual
      ? `MAN — ${unit.active_freq} MHz`
      : `CH ${unit.preset} — ${unit.preset_label}`;
    container.querySelector(`#${prefix}-active`).textContent = unit.mode === "OFF" ? "---.---" : unit.active_freq;
    container.querySelector(`#${prefix}-standby`).textContent = unit.mode === "OFF" ? "---.---" : unit.standby_freq;
    container.querySelector(`#${prefix}-mode-val`).textContent = unit.mode;
    container.querySelector(`#${prefix}-mode-btn`).classList.toggle("lit", unit.mode !== "OFF");
    container.querySelector(`#${prefix}-sql-val`).textContent = unit.squelch ? "ON" : "OFF";
    container.querySelector(`#${prefix}-sql-btn`).classList.toggle("lit", Boolean(unit.squelch));
    container.querySelector(`#${prefix}-ptt-btn`).classList.toggle("lit", Boolean(unit.tx));

    container.querySelector(`#${prefix}-rx`).classList.toggle("rx", Boolean(unit.rx) && unit.mode !== "OFF");
    container.querySelector(`#${prefix}-tx`).classList.toggle("tx", Boolean(unit.tx) && unit.mode !== "OFF");
    container.querySelector(`#${prefix}-guard`).classList.toggle("guard", Boolean(unit.guard_active) && unit.mode === "TR+G");

    const u = ui[prefix];
    const now = Date.now();
    const vol = container.querySelector(`#${prefix}-vol-slider`);
    const volBusy = u.volDragging || now < u.volGraceUntil || document.activeElement === vol;
    if (!volBusy) {
      vol.value = String(unit.volume ?? 75);
      container.querySelector(`#${prefix}-vol-val`).textContent = `${unit.volume ?? 75}%`;
    }

    const sel = container.querySelector(`#${prefix}-preset-select`);
    if (Array.isArray(presets)) {
      const signature = presets.map((p) => `${p.ch}|${p.freq}|${p.label}|${p.learned ? 1 : 0}`).join(";");
      if (signature !== presetSignatures[prefix]) {
        const previous = sel.value;
        const man = Array.from(sel.options).find((o) => o.value === "MAN");
        sel.innerHTML = presets
          .map((p) => `<option value="${p.ch}">CH ${String(p.ch).padStart(2, "0")} | ${p.freq} | ${p.label}</option>`)
          .join("");
        if (man) sel.insertBefore(man, sel.firstChild);
        if (previous && Array.from(sel.options).some((o) => o.value === previous)) sel.value = previous;
        presetSignatures[prefix] = signature;
      }
    }
    const selBusy = u.selActive || now < u.selGraceUntil || document.activeElement === sel;
    if (!selBusy) {
      const wanted = isManual ? "MAN" : String(unit.preset);
      let manOpt = Array.from(sel.options).find((o) => o.value === "MAN");
      if (isManual) {
        const text = `MAN — ${unit.active_freq} MHz`;
        if (!manOpt) {
          manOpt = document.createElement("option");
          manOpt.value = "MAN";
          sel.insertBefore(manOpt, sel.firstChild);
        }
        if (manOpt.textContent !== text) manOpt.textContent = text;
      } else if (manOpt) {
        manOpt.remove();
      }
      const hasOption = Array.from(sel.options).some((o) => o.value === wanted);
      if (hasOption && sel.value !== wanted) sel.value = wanted;
    }
  }

  return {
    setAircraft(meta) {
      if (!meta) return;
      const badge = container.querySelector("#radios-ac-badge");
      if (badge) badge.textContent = `${meta.name.toUpperCase()} — 20 PRESETS + GUARD`;
      const rl = meta.radio_labels;
      if (rl) {
        const c1t = container.querySelector("#comm1-title");
        const c1b = container.querySelector("#comm1-band");
        const c2t = container.querySelector("#comm2-title");
        const c2b = container.querySelector("#comm2-band");
        if (c1t) c1t.textContent = rl.comm1_title;
        if (c1b) c1b.textContent = `(${rl.comm1_band})`;
        if (c2t) c2t.textContent = rl.comm2_title;
        if (c2b) c2b.textContent = `(${rl.comm2_band})`;
      }
    },
    render(state) {
      if (state.comm1) renderUnit("comm1", state.comm1, state.comm1.presets || state.uhf_presets);
      if (state.comm2) renderUnit("comm2", state.comm2, state.comm2.presets || state.vhf_presets);
      const sync = state.preset_sync || {};
      syncRunning = Boolean(sync.running);
      syncBtn.textContent = syncRunning ? "STOP SYNC" : "SYNC PRESETS";
      syncBtn.classList.toggle("lit", syncRunning);
      const statusEl = container.querySelector("#radio-sync-status");
      statusEl.textContent = sync.message || "";
      const names = Array.isArray(state.preset_profiles) ? state.preset_profiles : [];
      const active = state.active_preset_profile || "";
      const sig = `${names.join("|")}#${active}`;
      if (sig !== profileSignature && document.activeElement !== profileSelect) {
        profileSelect.innerHTML = `<option value="">SERVER PROFILE…</option>` + names
          .map((n) => `<option value="${String(n).replace(/"/g, "&quot;")}">${String(n).replace(/</g, "&lt;")}</option>`)
          .join("");
        profileSelect.value = names.includes(active) ? active : "";
        profileSignature = sig;
      }
    },
  };
}
