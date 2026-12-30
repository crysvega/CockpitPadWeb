@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo [CockpitPad Web] Virtual environment not found. Looking for Python 3.10 or newer...
    set "PY_CMD="
    for %%V in (3.12 3.13 3.11 3.10) do (
        if not defined PY_CMD (
            py -%%V -c "import sys" >nul 2>&1
            if not errorlevel 1 set "PY_CMD=py -%%V"
        )
    )
    if not defined PY_CMD (
        python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
        if not errorlevel 1 set "PY_CMD=python"
    )
    if not defined PY_CMD (
        echo [CockpitPad Web] Python 3.10 or newer was not found.
        echo [CockpitPad Web] Run install_cockpitpad.bat to set everything up automatically,
        echo [CockpitPad Web] or download the standalone CockpitPadWeb.exe ^(no Python required^) from:
        echo [CockpitPad Web]   https://github.com/crysvega/CockpitPadWeb/releases/latest
        pause
        exit /b 1
    )
    echo [CockpitPad Web] Creating .venv with !PY_CMD!...
    !PY_CMD! -m venv .venv
    if not exist ".venv\Scripts\python.exe" (
        echo [CockpitPad Web] Could not create .venv. Run install_cockpitpad.bat for guided setup.
        pause
        exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)
:: Allow console mode for debugging.
for %%A in (%*) do (
    if /I "%%~A"=="--no-tray" goto :CONSOLE
)

if not exist ".venv\Scripts\pythonw.exe" goto :CONSOLE

:: Upgrade existing environments that do not yet include the tray dependencies.
".venv\Scripts\python.exe" -c "import pystray, PIL" >nul 2>&1
if errorlevel 1 (
    echo [CockpitPad Web] Installing or updating required packages...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [CockpitPad Web] Could not install the required packages. Run install_cockpitpad.bat.
        pause
        exit /b 1
    )
)

start "" ".venv\Scripts\pythonw.exe" run.py %*
exit /b 0

:CONSOLE
".venv\Scripts\python.exe" run.py %*
pause
