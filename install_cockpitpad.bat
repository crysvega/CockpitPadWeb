@echo off
setlocal
cd /d "%~dp0"
title CockpitPad Web Setup
echo ============================================================
echo   CockpitPad Web - Windows Setup
echo ============================================================
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup_windows.ps1" %*
set "SETUP_EXIT=%ERRORLEVEL%"
echo.
if not "%SETUP_EXIT%"=="0" (
    echo [CockpitPad Web] Setup did not complete. See the messages above.
)
pause
exit /b %SETUP_EXIT%
