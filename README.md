# CockpitPad Web

**CockpitPad Web** is a free, open-source local touch cockpit server for **DCS World** powered by **DCS-BIOS**, FastAPI, and WebSockets. Open it directly in Safari or Chrome on any **iPad, Android tablet, foldable, or phone** over your local Wi-Fi — no tablet app installation required.

## Features in v0.4.5

- **11 DCS aircraft profiles** — 10 aircraft/module groups plus a Generic fallback, with live automatic aircraft detection.
- **DCS-BIOS Live & Demo modes** — View and control a live DCS World cockpit through DCS-BIOS, or use the built-in Demo mode offline. The server automatically switches to Live when real DCS telemetry arrives.
- **Adaptive Checklist ↔ Waypoint Moving Map** — Interactive checklists while parked, with live auto-advance, and a waypoint moving map with a return-to-base view while flying.
- **Universal responsive layout** — Touch-friendly interface for tablets and phones of any size, in portrait or landscape, as well as desktop browsers.
- **MyRig XR support** — High-contrast webcam mode (`?cam=1`) and transparent VR overlays (`?bg=transparent`).
- **Windows System Tray** — Run in the background without a console window. View or copy the tablet URL, start or stop the server, view the log, or quit from the tray icon.
- **Native OpenKneeboard VR Kneeboard** — Open `/?vr=1` for native OpenKneeboard pages controlled with your HOTAS.

## Architecture

```
DCS World (DCS-BIOS Lua)
   │  UDP Multicast 239.255.50.10:5010 (binary export stream)
   ▼
CockpitPad Web Server (Python 3.12 + FastAPI + Uvicorn)
   │  ◄── UDP Commands 127.0.0.1:7778 (CONTROL_ID VALUE\n)
   │  ◄── WebSockets /ws (real-time multi-client state sync)
   ▼
Touch Web App (iPad / iPhone / Desktop Browser)
```

## MVP Panels Included

1. **F/A-18C Hornet UFC** — Live scratchpad, 5 option windows with selection cues (`:`), OS1–OS5 pushbuttons, numeric keypad, function keys (`A/P`, `IFF`, `TCN`, `ILS`, `D/L`, `BCN`, `ON/OFF`), COMM1/COMM2 channel selectors & pull, ADF, EMCON, and IP.
2. **F-16C Viper ICP & DED** — Live 5×25 Data Entry Display (switchable phosphor green / amber), `COM1`, `COM2`, `IFF`, `LIST`, `A-A`, `A-G`, full numeric keypad with `RCL` / `ENTR`, 4-way DCS switch (`RTN/SEQ/UP/DN`), `INC/DEC` rocker, `DRIFT C/O`, `WARN RST`, and `WX`.
3. **Dual Radio Stack (UHF / VHF)** — COMM 1 (UHF) and COMM 2 (VHF) with active & standby frequencies, `SWAP`, 20 named preset channels per band, `MODE` (`OFF / TR / TR+G`), `SQL`, Guard monitor (`243.000 / 121.500`), volume sliders, and TX/RX indicators.
4. **Generic Switches & Annunciator Lights** — Guarded `MASTER ARM` & `FUEL DUMP`, `LANDING GEAR` with realistic `TRANSIT` → 3-green indicators, `ARRESTING HOOK`, 3-position `FLAPS`, `CANOPY`, `EXT LIGHTS`, `APU`, `NVG MODE`, 11-lamp Caution/Warning Matrix, `LAMP TEST`, and `MASTER CAUTION RESET`.

## Built-in Interactive Demo Simulator

CockpitPad Web starts in **LIVE** mode by default (v0.4.2) and switches from Demo to Live automatically when DCS telemetry arrives. Start with `--mode demo` to use the built-in demo simulator and test every button, display, radio, and switch on your tablet or phone even when DCS World is closed. Tap the **DEMO SIM / LIVE DCS-BIOS** pill in the top bar at any time to switch modes.

## Installation

### Option 1: Standalone Windows Release (No Python Required)

1. Download **`CockpitPadWeb-v0.4.5-Windows.zip`** from the [latest GitHub Release](https://github.com/crysvega/CockpitPadWeb/releases/latest).
2. Extract the ZIP to a folder of your choice.
3. Double-click **`CockpitPadWeb.exe`**. If Windows SmartScreen appears, click **More info** → **Run anyway**.
4. *(Recommended)* Double-click **`setup_dcs_and_firewall.bat`** to install the DCS export script, check DCS-BIOS, allow TCP port `8080` through Windows Firewall, and optionally create a Desktop shortcut.

See `README.txt` inside the ZIP for the full Quick Start.

### Option 2: From Source (`install_cockpitpad.bat`)

1. Download or clone this repository.
2. Double-click **`install_cockpitpad.bat`**. The setup wizard:
   - Finds Python 3.10 or newer (`py -3.12`, `py -3.13`, `py -3.11`, `py -3.10`, or `python`), or offers to install Python 3.12 with `winget`.
   - Creates the `.venv` virtual environment and installs `requirements.txt`.
   - Copies `scripts\CockpitPadExport.lua` into `Saved Games\DCS\Scripts` (and `DCS.openbeta`) and adds it to `Export.lua`, creating a timestamped `.bak` backup first. Running setup again never duplicates the entry.
   - Checks whether DCS-BIOS is installed and explains how to get it if it is missing (Demo mode works without it).
   - Offers to add a Windows Firewall rule for inbound TCP `8080` and a Desktop shortcut.
3. Double-click **`start_cockpitpad.bat`** to start the server.

## Quick Start (Windows)

Double-click **`start_cockpitpad.bat`**, or run from PowerShell:

```powershell
# Run from the directory where you cloned CockpitPadWeb
.venv\Scripts\python.exe run.py
```

Optional CLI flags:

```powershell
.venv\Scripts\python.exe run.py --host 0.0.0.0 --port 8080 --mode demo
.venv\Scripts\python.exe run.py --no-tray
```

## Windows System Tray

On Windows, **`CockpitPadWeb.exe`** and **`start_cockpitpad.bat`** run in the system tray (next to the clock) without keeping a console window open. You may need to click the upward arrow in the notification area to see the icon. A green icon means the server is running; a muted icon means it is stopped.

Hover over the icon to see the current tablet URL. Right-click it to:

- Copy the tablet URL by clicking the status line or **Copy Tablet URL**.
- **Open in Browser** on this PC.
- **Show Tablet URL...** to see the main URL, the VR Kneeboard URL, and the CAM mode URL. Left-clicking the tray icon also opens this window.
- **Stop Server** or **Start Server** without closing the tray icon.
- **View Log** to troubleshoot problems. For the standalone executable, the log is `data\cockpitpad.log` (or `%LOCALAPPDATA%\CockpitPadWeb\cockpitpad.log` if that folder is not writable). When running from source, it is `logs\cockpitpad.log`.
- **Quit** to stop the server and close the tray icon.

For debugging, run `.venv\Scripts\python.exe run.py --no-tray` or `start_cockpitpad.bat --no-tray` to keep the server in the console. On Linux, the server runs in the console by default. If you are upgrading an existing source installation, the launcher installs any missing tray dependencies automatically.

### Connect from iPad, iPhone

1. Make sure your tablet/phone is on the same local Wi-Fi network as your PC.
2. Open the **LAN URL** shown by the system tray icon (**Show Tablet URL...**), or printed in the terminal when using `--no-tray` (for example `http://<PC_LAN_IP>:8080`).
3. *(Optional)* Use **Add to Home Screen** (iOS Safari / Android Chrome) for full-screen standalone cockpit mode.

### Windows Firewall Note

If your tablet cannot reach `http://<PC_LAN_IP>:8080`, allow inbound TCP port `8080` on your Private network profile in Windows Defender Firewall:

```powershell
New-NetFirewallRule -DisplayName "CockpitPad Web (TCP 8080)" -Direction Inbound -Protocol TCP -LocalPort 8080 -Action Allow -Profile Private
```

## DCS-BIOS Setup (For Live DCS World Telemetry)

1. Install **DCS-BIOS** (Skunkworks / Flightpanels fork) into `%USERPROFILE%\Saved Games\DCS\Scripts\DCS-BIOS`.
2. Ensure `%USERPROFILE%\Saved Games\DCS\Scripts\Export.lua` includes:
   ```lua
   dofile(lfs.writedir()..[[Scripts\DCS-BIOS\BIOS.lua]])
   ```
3. Launch a mission in DCS World and toggle CockpitPad Web to **LIVE DCS-BIOS** in the top bar.

## Running Tests

```powershell
.venv\Scripts\python.exe -m pytest -v
```

## Building the Standalone Executable

On Windows, after running `install_cockpitpad.bat`:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
powershell -NoProfile -ExecutionPolicy Bypass -File packaging\build_windows_exe.ps1
```

This produces `dist\CockpitPadWeb.exe` (PyInstaller one-file build with `frontend/`, `profiles/`, and `scripts/CockpitPadExport.lua` bundled). `build/`, `dist/`, and `release/` are ignored by Git.

## License

Released under the [MIT License](LICENSE).

## Aircraft Selector & Supported DCS Modules (v0.2.0)

CockpitPad Web includes a top-bar **Aircraft Selector** (persisted in `localStorage`) with **Live DCS-BIOS Auto-Detection** (`_ACFT_NAME`, toggleable via the `AUTO` badge) and **11 selectable profiles** (10 dedicated DCS aircraft + Generic fallback):

1. **F/A-18C Hornet** — UFC + Master Arm, A/A, A/G, Gear, Hook, Flaps & Alerts
2. **F-16C Viper** — ICP + 5x25 DED + Master Arm, CAT I/III, CMDS, Gear & Lights
3. **A-10C II Tank Killer** — UFC, AHCP (Master Arm/Gun/Laser/TGP/CICU/JTRS/IFFCC), CMSP, Gear/Flaps & Alerts
4. **F-14B Tomcat** — ACM Panel, Variable Wing Sweep, TACAN, ARC-159/182 Radios, Gear & Hook
5. **AH-64D Apache** — Phosphor EUFD, Alphanumeric Keyboard Unit (KU), Master Arm, WAS & Chaff/Flare
6. **F-15E Strike Eagle** — 6-Line UFC + PB1-PB10, Master Arm, A/A/A-G/NAV, Comm 1/2, Gear/Flaps/Airbrake
7. **AV-8B Harrier** — UFC + 5-Window ODU, Master Arm, H2O Water Injection, Flaps & Nozzle Angle Presets
8. **Mirage 2000C** — PCN Dual LED Navigation, PCA Armament, V/UHF & UHF Radios & Autopilot
9. **Ka-50 Black Shark III** — PVI-800 Navigation, Weapons/Laser/Cannon/Flare & Illuminated Blue Autopilot Channels
10. **FC3 / Su-25T / Su-33** — Flaming Cliffs Master Modes (1-7), Weapons/CM, Autopilot, Gear/Hook/Flaps/Airbrake/Lights
11. **Generic (Any DCS Module)** — Universal Cockpit Controls + Quick Comms + Caution/Warning Matrix (also used as graceful Live DCS-BIOS fallback for unrecognized modules)

Every aircraft shares the **Radios** (with aircraft-adapted band labels) and **Switches & Lights** views, allowing multi-device setups (e.g., Aircraft Cockpit on iPad + Radios on iPhone).

## VR Kneeboard Mode (OpenKneeboard)

CockpitPad Web **v0.4.3** includes a dedicated **VR Kneeboard Mode** (`/?vr=1`) designed for **OpenKneeboard** and **micro-OLED VR headsets** (pure `#000000` background, optional `NVG` night theme, 3:4 `768×1024` layout, automatic Checklist ↔ Waypoint Map switching, Radios quick view, and HOTAS/keyboard shortcuts).

- **#1 zero-window setup — OpenKneeboard Web Dashboard:** in **OpenKneeboard → Settings → Tabs → Add a Tab → Web Dashboard**, paste `http://127.0.0.1:8080/?vr=1` (preferred size `768×1024`, requested automatically). On OpenKneeboard v1.9+, CockpitPad exposes five native kneeboard pages (**Auto**, **Checklist**, **Moving Map (Route)**, **RTB / Way Home**, **Radios**), so **Next Page / Previous Page** on your HOTAS switches views directly.
- **Fallback — Window Capture:** run `start_vr_kneeboard.bat` to open a chromeless `768×1024` window and capture it with OpenKneeboard Window Capture.
- **Full setup guide:** see [`docs/VR_OPENKNEEBOARD.md`](docs/VR_OPENKNEEBOARD.md)
- **MyRig XR setup guide:** see [`docs/VR_MYRIG_XR.md`](docs/VR_MYRIG_XR.md) for physical tablet webcam passthrough and direct transparent overlays.

## Support

If you find CockpitPad Web useful, you can support development on [Buy Me a Coffee](https://buymeacoffee.com/CrysVega).
