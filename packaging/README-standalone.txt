CockpitPad Web v0.4.5 - Standalone Windows Release
==================================================

No Python installation is required.

QUICK START
-----------
1. Extract this ZIP to a folder of your choice (for example C:\CockpitPadWeb).
2. Double-click "CockpitPadWeb.exe". Windows may show a SmartScreen prompt for
   unsigned apps: click "More info" and then "Run anyway".
3. CockpitPad Web runs as an icon in the system tray next to the clock.
   Click it, or right-click and choose "Show Tablet URL...", to see and copy
   the LAN URL, for example http://192.168.1.20:8080. The icon may be hidden
   under the upward arrow in the tray. Right-click to stop or start the server,
   view the log, or quit.
4. On your iPad, iPhone, or Android tablet (same Wi-Fi network), open that URL
   in Safari or Chrome. No app installation is needed on the tablet.

OPTIONAL SETUP (recommended)
----------------------------
Double-click "setup_dcs_and_firewall.bat" to:
- Install scripts\CockpitPadExport.lua into Saved Games\DCS (and DCS.openbeta)
  and add it to Export.lua. A timestamped backup of Export.lua is created first.
  This enables the moving map and parked/flying detection.
- Check whether DCS-BIOS is installed (needed for live cockpit telemetry).
- Add a Windows Firewall rule for inbound TCP 8080 so tablets can connect.
- Create a "CockpitPad Web" shortcut on your Desktop.

Demo mode works immediately without DCS-BIOS. To start in Demo mode, run:
    CockpitPadWeb.exe --mode demo

VR KNEEBOARD
------------
Double-click "start_vr_kneeboard.bat" to start the server (if needed) and open
a chromeless 768x1024 kneeboard window at http://127.0.0.1:8080/?vr=1

USER DATA
---------
Logs (cockpitpad.log) and saved radio preset profiles are stored in the "data" folder next to
CockpitPadWeb.exe (or in %LOCALAPPDATA%\CockpitPadWeb if that folder is not writable).

COMMAND LINE OPTIONS
--------------------
    CockpitPadWeb.exe --port 8080 --mode live
    CockpitPadWeb.exe --no-tray --port 8080

Use --no-tray to run without the system tray icon; output is written to the log.

LINKS
-----
Source code and documentation: https://github.com/crysvega/CockpitPadWeb
DCS-BIOS:                      https://github.com/DCS-Skunkworks/dcs-bios/releases
Support:                       https://buymeacoffee.com/CrysVega
