<#
.SYNOPSIS
    Builds the standalone CockpitPadWeb.exe with PyInstaller.

.DESCRIPTION
    Installs PyInstaller into .venv if needed (build-only dependency, not in
    requirements.txt), builds dist\CockpitPadWeb.exe from packaging\cockpitpad.spec,
    and creates the standalone Windows release ZIP and SHA-256 checksums.
    Run from anywhere:  powershell -ExecutionPolicy Bypass -File packaging\build_windows_exe.ps1
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "[build] .venv not found. Run install_cockpitpad.bat first." -ForegroundColor Yellow
    exit 1
}

& $VenvPython -m PyInstaller --version *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[build] Installing PyInstaller into .venv ..."
    & $VenvPython -m pip install -r (Join-Path $Root "requirements-dev.txt") --quiet --disable-pip-version-check
    if ($LASTEXITCODE -ne 0) { exit 1 }
}

Write-Host "[build] Building dist\CockpitPadWeb.exe ..."
& $VenvPython -m PyInstaller --noconfirm --clean --distpath (Join-Path $Root "dist") --workpath (Join-Path $Root "build") (Join-Path $Root "packaging\cockpitpad.spec")
if ($LASTEXITCODE -ne 0) {
    Write-Host "[build] PyInstaller failed." -ForegroundColor Red
    exit 1
}

$exe = Join-Path $Root "dist\CockpitPadWeb.exe"
if (-not (Test-Path $exe)) {
    Write-Host "[build] dist\CockpitPadWeb.exe was not produced." -ForegroundColor Red
    exit 1
}
$size = [math]::Round((Get-Item $exe).Length / 1MB, 1)
Write-Host "[build] Done: $exe ($size MB)" -ForegroundColor Green

Write-Host "[build] Creating the Windows release package ..."
& $VenvPython (Join-Path $Root "packaging\package_release.py")
if ($LASTEXITCODE -ne 0) {
    Write-Host "[build] Could not create the release package." -ForegroundColor Red
    exit 1
}
