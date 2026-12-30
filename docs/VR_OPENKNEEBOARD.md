# CockpitPad Web — VR Kneeboard Mode (OpenKneeboard)

CockpitPad Web **v0.4.3** includes a dedicated **VR Kneeboard Mode (`/?vr=1`)** designed for **OpenKneeboard** (OpenXR / SteamVR) and high-contrast **micro-OLED VR headsets** (such as the Pimax Dream Air SE, Bigscreen Beyond, or Quest / Varjo headsets).

**Recommended setup: add `http://127.0.0.1:8080/?vr=1` as an OpenKneeboard _Web Dashboard_ tab.** No extra browser window is needed, and on OpenKneeboard v1.9+ the kneeboard's **Next Page / Previous Page** bindings switch between **Auto → Checklist → Moving Map (Route) → RTB / Way Home → Radios** without a mouse.

---

## Features

- **Pure-Black Micro-OLED Palette (`#000000`)**: True black background eliminates gray glow and keeps peripheral cockpit vision clear in OLED headsets, with an optional phosphor-green **NVG** night-vision theme (`&theme=nvg` or press `N`).
- **3:4 Portrait Kneeboard Layout (`768×1024`)**: Oversized, high-contrast VR typography with a slim 1-line header (`Aircraft · PARKED/FLYING · C1/C2 freqs · View · OLED/NVG`) and zero browser chrome.
- **Automatic Phase Switching**:
  - **Parked**: Live interactive **Checklist** with DCS-BIOS auto-completion signals.
  - **Flying**: High-contrast **Waypoint Moving Map** with clickable **Way Home (RTB)** toggle and Quick-Reference kneeboard strip.
  - **Radios (`RAD`)**: Quick-access **COMM 1 & COMM 2** active/standby frequencies, `SWAP`, `SYNC PRESETS`, and clickable mission preset channels.
- **Native OpenKneeboard Pages (v1.9+)**: Five built-in kneeboard pages exposed through OpenKneeboard's experimental *Page-Based Web Applications* API.
- **Auto-Live**: the server starts in **Live** mode, and if it is in Demo mode when real DCS telemetry arrives (`CockpitPadExport.lua` or DCS-BIOS), it switches to **Live** automatically. The VR header shows `LIVE · DCS` (green) while DCS packets are flowing and `LIVE · WAIT DCS` (amber) while Live mode is waiting for DCS to enter a cockpit.
- **Hands-Free Checklist Auto-Advance**: checklist stages advance on their own from live DCS signals, and the stage follows take-off and landing.
- **Hands-Free Keyboard / HOTAS Control**: Advance checklist steps, switch stages or waypoints, toggle **Way Home RTB**, or switch themes directly from your HOTAS (via VoiceAttack, Joystick Gremlin, or OpenKneeboard bindings).

---

## Method 1 (Recommended): OpenKneeboard Web Dashboard

1. Download and install **OpenKneeboard** from [openkneeboard.com](https://openkneeboard.com) if you don't already have it.
2. Start CockpitPad Web, e.g. double-click **`start_cockpitpad.bat`** (Live mode). You can confirm it is running by opening `http://127.0.0.1:8080/api/status` in a browser.
3. In **OpenKneeboard**, go to **Settings → Tabs → Add a Tab → Web Dashboard**.
4. Paste the URL:
   ```
   http://127.0.0.1:8080/?vr=1
   ```
   CockpitPad asks OpenKneeboard for a preferred size of **`768×1024`** (3:4 portrait), so the tab is sized correctly automatically.
5. In **OpenKneeboard → Settings → VR**:
   - Enable **OpenXR** (for Pimax / native OpenXR DCS) and/or SteamVR as appropriate.
   - Enable **Gaze Zoom** for effortless reading of small frequencies and waypoint numbers when you glance down at your knee.
   - Set **Normal Opacity** to `85–95%` and **Zoomed Opacity** to `100%`.
   - **Micro-OLED Tip (Pimax Dream Air SE)**: Because CockpitPad VR Kneeboard uses a true `#000000` black background, keeping opacity high gives razor-sharp floating text and map lines with zero milky gray box.

### Why Web Dashboard instead of Window Capture?

- **No extra window**: OpenKneeboard renders the page itself — no Edge/Chrome window to keep open on the desktop.
- **No frozen rendering**: a browser window hidden behind fullscreen DCS can be throttled by Windows; the Web Dashboard is rendered by OpenKneeboard directly.
- **Native pages**: on OpenKneeboard v1.9+, the page bindings work directly on the kneeboard.

### Native Pages (OpenKneeboard v1.9+)

CockpitPad VR Kneeboard registers itself as a **Page-Based Web Application** (experimental OpenKneeboard feature `PageBasedContent`, version `2024073001`). It exposes five fixed pages, all `768×1024`:

| Page | Content |
| --- | --- |
| 1 | **Auto** — Checklist while `PARKED`, Waypoint Moving Map while `FLYING` |
| 2 | **Checklist** |
| 3 | **Moving Map (Route)** — if Home / RTB is currently selected, restores the last active route waypoint |
| 4 | **RTB / Way Home** — locks the destination to **Home** (index 0) and shows bold `RTB ACTIVE` guidance with bearing, distance and ETA home. **Previous Page** returns to the route waypoint |
| 5 | **Radios** — live `COMM 1` & `COMM 2` frequencies and preset sheet |

- Bind **Next Page** / **Previous Page** in **OpenKneeboard → Settings → Input** to buttons on your HOTAS (e.g. your MOZA throttle or stick). Pressing them switches the CockpitPad view directly.
- If you tap the `AUTO` / `CL` / `MAP` / `RAD` header buttons, tap the `C1/C2` frequency block, or press `V`, CockpitPad asks OpenKneeboard to move to the matching page (`RequestPageChange`), so OpenKneeboard's page indicator stays in sync.
- Inside OpenKneeboard the footer reads `PAGE X/5 · HOTAS: NEXT / PREV PAGE · AUTO-LIVE DCS`, and mouse-only hints such as `TAP FOR RTB` are hidden, because the in-game overlay does not receive mouse clicks (only a graphics tablet such as a Wacom sends clicks).
- If your OpenKneeboard version does not support page-based content, the kneeboard still works normally: use the header buttons, pointer clicks, or the keyboard shortcuts below.

> **Note:** `&view=` sets the startup view. In a page-based Web Dashboard, OpenKneeboard decides which page is shown first (normally page 1, **Auto**); CockpitPad requests the page matching `&view=` when it starts.

---

## Method 2 (Fallback): Window Capture (`start_vr_kneeboard.bat`)

Use this if you also want a desktop window, or if you use an older OpenKneeboard build without Web Dashboard support.

Double-click **`start_vr_kneeboard.bat`** in the CockpitPad Web root folder:

1. Checks whether CockpitPad Web is already running on `http://127.0.0.1:8080/api/status`. If not, starts it automatically in **Live** mode in the background.
2. Opens a dedicated chromeless **`768×1024`** Microsoft Edge (or Chrome) app window titled **`CockpitPad VR Kneeboard`** using an isolated browser profile (`%TEMP%\CockpitPadVRProfile`) so it never merges into your regular browser tabs. The launcher passes `--disable-backgrounding-occluded-windows` so the browser keeps rendering when DCS covers the window in fullscreen.

Then capture it:

1. Launch **`start_vr_kneeboard.bat`** so the **`CockpitPad VR Kneeboard`** window is open.
2. Open **OpenKneeboard → Settings → Tabs → Add a Tab → Window Capture**.
3. Select **`CockpitPad VR Kneeboard`** from the running windows list.
4. Configure the tab with these recommended settings:
   - **Match Window Title**: `CockpitPad VR Kneeboard` (Exact or Contains)
   - **Capture Method**: **Windows Graphics Capture** (best performance & crispest text; works even when the window is behind DCS, as long as it is **not minimized**)
   - **Send Input**: Enabled if you want to interact with the kneeboard using a mouse, Wacom tablet, or OpenKneeboard pointer.
5. Apply the same **Settings → VR** options (OpenXR, Gaze Zoom, opacity) described in Method 1.

> **Important:** Do **not** minimize the `CockpitPad VR Kneeboard` window on your desktop — Windows pauses capture for minimized windows. Leaving it open behind DCS works cleanly with Windows Graphics Capture.

---

## URL Query Options

You can customize the startup view or theme by appending query parameters to `http://127.0.0.1:8080/?vr=1`:

| Parameter | Values | Default | Description |
| --- | --- | --- | --- |
| `vr` | `1` / `true` | — | Enables dedicated VR Kneeboard mode & sets window title to `CockpitPad VR Kneeboard`. |
| `view` | `auto` \| `checklist` \| `map` \| `rtb` \| `radios` | `auto` | `auto` switches automatically between Checklist (`Parked`) and Waypoint Map (`Flying`). |
| `theme` | `oled` \| `nvg` | `oled` | `oled` = pure black high-contrast; `nvg` = dark phosphor-green night-vision tint. |

**Examples:**
- Default auto kneeboard: `http://127.0.0.1:8080/?vr=1`
- Night sortie NVG map: `http://127.0.0.1:8080/?vr=1&view=map&theme=nvg`
- Dedicated Radios tab: `http://127.0.0.1:8080/?vr=1&view=radios`
- RTB / Way Home: `http://127.0.0.1:8080/?vr=1&view=rtb`

---

## Hands-Free Keyboard & HOTAS Shortcuts

These shortcuts work when the kneeboard receives keyboard input: directly in the `CockpitPad VR Kneeboard` window (Window Capture), via OpenKneeboard input forwarding, or via **VoiceAttack** / **Joystick Gremlin**. In a Web Dashboard, OpenKneeboard's own **Next Page / Previous Page** bindings are the simplest way to switch views.

| Key | Action |
| --- | --- |
| `Space` / `Enter` | Check off the current active checklist step (when Checklist is visible) |
| `PageUp` / `[` | Previous checklist stage (Checklist) **or** Previous Waypoint (Map) |
| `PageDown` / `]` | Next checklist stage (Checklist) **or** Next Waypoint (Map) |
| `H` | Toggle **Way Home (RTB)** destination on the Map (returns to last active route waypoint on second press) |
| `V` | Cycle view (`AUTO` → `CL` → `MAP` → `RTB` → `RAD`) |
| `N` | Toggle **OLED** ↔ **NVG** night-vision theme |
| `R` | Reset current checklist stage |

### Binding to Your HOTAS
- **OpenKneeboard (Web Dashboard, v1.9+)**: bind **Next Page** / **Previous Page** to HOTAS buttons to switch **Auto → Checklist → Moving Map (Route) → RTB / Way Home → Radios**.
- **VoiceAttack**: Create commands (e.g. *"Check step"*, *"Way home"*, *"Next waypoint"*, *"Night kneeboard"*) and set **Send command to** → **Specific Window: `CockpitPad VR Kneeboard`** (Window Capture method).
- **Joystick Gremlin**: Map a spare 4-way hat on your throttle/stick to `Space`, `PageUp`, `PageDown`, and `H` for eyes-free kneeboard control in VR.


---

## Auto-Live (v0.4.2)

- `start_cockpitpad.bat` and `run.py` start in **Live** mode by default. Use `run.py --mode demo` for the offline demo simulator.
- The `CockpitPadExport.lua` UDP listener (`127.0.0.1:5012`) and the DCS-BIOS multicast listener keep listening even while the server is in Demo mode.
- When a real DCS packet arrives while the server is in Demo mode (for example after Demo was selected in the browser), CockpitPad switches to **Live** and broadcasts the new mode to every connected client, including the VR kneeboard. Because of this, selecting **Demo** while DCS is actively sending telemetry switches back to Live on the next packet; stop the mission or close DCS first if you want to stay in Demo.
- `/api/status` and every WebSocket status payload include `dcs_live` (`dcs_connected`), and `state.flight.connected` is true while live export packets are flowing.
- In a plain browser or the `start_vr_kneeboard.bat` window, click the `DEMO` / `LIVE` badge in the VR header to toggle the mode. Inside OpenKneeboard the badge is display-only.

## Hands-Free Checklist Auto-Advance (v0.4.2)

- While live DCS signals are available, CockpitPad counts the steps in the displayed checklist stage that have a live signal.
- When every signal-backed step in that stage is complete (and the stage has at least one signal-backed step), the kneeboard holds the completed stage for about **1.2 seconds** so you can see it turn green, then moves to the next stage.
- Stages without any live signal never auto-skip.
- If you pick a stage yourself (stage tabs or `PageUp` / `PageDown`), auto-advance pauses so it does not fight your choice. It resumes after **Reset** (`R`), an aircraft change, or a flight-phase change.
- When the flight phase changes from `PARKED` to `FLYING` and the checklist is still on a cold-start stage (`power`, `engines`, `checks`, `taxi`), it jumps to **Navigation & autopilot** (climb). When the phase changes from `FLYING` back to `PARKED`, it jumps to **Shut down**.
