@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

set "VR_URL=http://127.0.0.1:8080/?vr=1"
set "STATUS_URL=http://127.0.0.1:8080/api/status"
set "VR_PROFILE=%TEMP%\CockpitPadVRProfile"

:: Check if CockpitPad Web is already running on port 8080
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -Uri '%STATUS_URL%' -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }"
if errorlevel 1 (
    echo [CockpitPad VR] Server not running on port 8080. Starting CockpitPad Web in Live mode...
    if exist "CockpitPadWeb.exe" (
        start "CockpitPad Web Server" /MIN "CockpitPadWeb.exe" --mode live
    ) else if exist ".venv\Scripts\pythonw.exe" (
        start "" /B ".venv\Scripts\pythonw.exe" run.py --mode live
    ) else if exist ".venv\Scripts\python.exe" (
        start "CockpitPad Web Server" /MIN ".venv\Scripts\python.exe" run.py --mode live
    ) else (
        echo [CockpitPad VR] No CockpitPadWeb.exe or .venv found. Running start_cockpitpad.bat first...
        start "CockpitPad Web Server" /MIN cmd /c "start_cockpitpad.bat --mode live"
    )

    :: Wait up to 10 seconds for the server to become ready
    for /L %%i in (1,1,10) do (
        timeout /t 1 /nobreak >nul
        powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -Uri '%STATUS_URL%' -TimeoutSec 1; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }"
        if not errorlevel 1 goto :SERVER_READY
    )
)

:SERVER_READY
:: Locate Microsoft Edge (preferred) or Google Chrome fallback
set "BROWSER="
if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" (
    set "BROWSER=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
) else if exist "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" (
    set "BROWSER=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
) else if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" (
    set "BROWSER=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
) else if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" (
    set "BROWSER=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
)

if "%BROWSER%"=="" (
    echo [CockpitPad VR] Microsoft Edge or Chrome not found. Opening in default browser...
    start "" "%VR_URL%"
    exit /b 0
)

echo [CockpitPad VR] Launching chromeless 768x1024 kneeboard window...
start "" "%BROWSER%" --app="%VR_URL%" --window-size=768,1024 --user-data-dir="%VR_PROFILE%" --disable-backgrounding-occluded-windows
endlocal
