@echo off
setlocal
cd /d "%~dp0"
title CockpitPad Web - DCS and Firewall Setup
echo ============================================================
echo   CockpitPad Web - DCS export script and Firewall setup
echo ============================================================
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup_windows.ps1" -Standalone %*
echo.
pause
