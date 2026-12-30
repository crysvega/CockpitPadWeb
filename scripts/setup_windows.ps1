<#
.SYNOPSIS
    CockpitPad Web setup wizard for Windows.

.DESCRIPTION
    Source mode (default, called by install_cockpitpad.bat):
      1. Detects Python 3.10+ (py -3.12, py -3.13, py -3.11, py -3.10, python) and
         optionally installs Python 3.12 with winget.
      2. Creates .venv and installs requirements.txt.
      3. Installs scripts\CockpitPadExport.lua into Saved Games\DCS and DCS.openbeta,
         safely adding it to Export.lua (with a timestamped backup).
      4. Checks for DCS-BIOS.
      5. Optionally adds a Windows Firewall rule for inbound TCP 8080.
      6. Optionally creates a Desktop shortcut.

    Standalone mode (-Standalone, called by setup_dcs_and_firewall.bat in the
    CockpitPadWeb.exe release ZIP): skips the Python / .venv steps.

.PARAMETER Standalone
    Skip Python detection and virtual environment creation.

.PARAMETER NonInteractive
    Never prompt; answer every [Y/N] question with its default (used for testing).

.PARAMETER SavedGamesRoot
    Override the folder that contains the DCS / DCS.openbeta folders
    (default: %USERPROFILE%\Saved Games). Intended for testing.

.PARAMETER SkipFirewall
    Do not check or offer the Windows Firewall rule.

.PARAMETER SkipShortcut
    Do not offer the Desktop shortcut.
#>
[CmdletBinding()]
param(
    [switch]$Standalone,
    [switch]$NonInteractive,
    [string]$SavedGamesRoot = "",
    [switch]$SkipFirewall,
    [switch]$SkipShortcut
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$ExportLine = 'pcall(function() dofile(lfs.writedir()..[[Scripts\CockpitPadExport.lua]]) end)'
$FirewallRuleName = "CockpitPad Web (TCP 8080)"
$Summary = New-Object System.Collections.Generic.List[string]
$LF = [string][char]10
$CRLF = [string][char]13 + [string][char]10

function Write-Step([string]$Text) { Write-Host ""; Write-Host "== $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text) { Write-Host "  [OK] $Text" -ForegroundColor Green }
function Write-Info([string]$Text) { Write-Host "  $Text" }
function Write-Warn2([string]$Text) { Write-Host "  [!] $Text" -ForegroundColor Yellow }

function Ask-YesNo([string]$Question, [bool]$DefaultYes = $true) {
    $hint = if ($DefaultYes) { "[Y/n]" } else { "[y/N]" }
    if ($NonInteractive) {
        Write-Info "$Question $hint -> (non-interactive, default: $(if ($DefaultYes) { 'Y' } else { 'N' }))"
        return $DefaultYes
    }
    while ($true) {
        $answer = Read-Host "  $Question $hint"
        if ([string]::IsNullOrWhiteSpace($answer)) { return $DefaultYes }
        switch ($answer.Trim().ToLowerInvariant()) {
            "y" { return $true }
            "yes" { return $true }
            "n" { return $false }
            "no" { return $false }
        }
    }
}

function Get-PythonVersion([string]$Exe, [string[]]$PrefixArgs) {
    try {
        $out = & $Exe @PrefixArgs -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
        $text = ($out | Select-Object -First 1).ToString().Trim()
        $v = $null
        if ([version]::TryParse($text, [ref]$v)) { return $v }
    } catch { }
    return $null
}

function Find-Python {
    $candidates = @(
        @{ Exe = "py"; Args = @("-3.12"); Label = "py -3.12" },
        @{ Exe = "py"; Args = @("-3.13"); Label = "py -3.13" },
        @{ Exe = "py"; Args = @("-3.11"); Label = "py -3.11" },
        @{ Exe = "py"; Args = @("-3.10"); Label = "py -3.10" },
        @{ Exe = "python"; Args = @(); Label = "python" }
    )
    foreach ($c in $candidates) {
        if (-not (Get-Command $c.Exe -ErrorAction SilentlyContinue)) { continue }
        $v = Get-PythonVersion $c.Exe $c.Args
        if ($v -and $v -ge [version]"3.10") {
            return @{ Exe = $c.Exe; Args = $c.Args; Label = $c.Label; Version = $v }
        }
    }
    return $null
}

function Refresh-Path {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = (@($machine, $user) | Where-Object { $_ }) -join ";"
}

# ---------------------------------------------------------------- Python / venv
if (-not $Standalone) {
    Write-Step "Python"
    $py = Find-Python
    if (-not $py) {
        Write-Warn2 "Python 3.10 or newer was not found."
        if (Get-Command winget -ErrorAction SilentlyContinue) {
            if (Ask-YesNo "Install Python 3.12 now with winget?" $true) {
                Write-Info "Running: winget install -e --id Python.Python.3.12"
                try {
                    & winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
                } catch {
                    Write-Warn2 "winget failed: $($_.Exception.Message)"
                }
                Refresh-Path
                $py = Find-Python
            }
        }
        if (-not $py) {
            Write-Warn2 "Please install Python 3.12 from https://www.python.org/downloads/"
            Write-Info "(tick 'Add python.exe to PATH' in the installer), then run install_cockpitpad.bat again."
            Write-Info "Alternatively, download the standalone CockpitPadWeb.exe from:"
            Write-Info "  https://github.com/crysvega/CockpitPadWeb/releases/latest"
            exit 1
        }
        Write-Ok "Python installed."
    }
    Write-Ok "Using $($py.Label) (Python $($py.Version))"
    $Summary.Add("Python: $($py.Label) ($($py.Version))")

    Write-Step "Virtual environment and dependencies"
    $VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
    if (-not (Test-Path $VenvPython)) {
        Write-Info "Creating .venv ..."
        & $py.Exe @($py.Args) -m venv (Join-Path $Root ".venv")
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $VenvPython)) {
            Write-Warn2 "Could not create .venv."
            exit 1
        }
        Write-Ok ".venv created"
    } else {
        Write-Ok ".venv already exists"
    }
    & $VenvPython -m pip install --upgrade pip --quiet --disable-pip-version-check
    & $VenvPython -m pip install -r (Join-Path $Root "requirements.txt") --quiet --disable-pip-version-check
    if ($LASTEXITCODE -ne 0) {
        Write-Warn2 "Installing requirements.txt failed. Check your internet connection and retry."
        exit 1
    }
    Write-Ok "Dependencies installed"
    $Summary.Add("Virtual environment: .venv ready")
} else {
    Write-Step "Standalone mode"
    Write-Ok "Using CockpitPadWeb.exe (Python setup skipped)"
}

# ---------------------------------------------------------------- DCS scripts
Write-Step "DCS World export script (CockpitPadExport.lua)"
$LuaSource = Join-Path $Root "scripts\CockpitPadExport.lua"
if (-not (Test-Path $LuaSource)) {
    Write-Warn2 "scripts\CockpitPadExport.lua not found next to the installer; skipping DCS setup."
    $Summary.Add("DCS export script: source file missing")
} else {
    if ([string]::IsNullOrWhiteSpace($SavedGamesRoot)) {
        $SavedGamesRoot = Join-Path $env:USERPROFILE "Saved Games"
    }
    $dcsDirs = @(@("DCS", "DCS.openbeta") | ForEach-Object { Join-Path $SavedGamesRoot $_ } | Where-Object { Test-Path $_ -PathType Container })
    if ($dcsDirs.Count -eq 0) {
        Write-Info "No DCS World 'Saved Games' folder found (looked for DCS and DCS.openbeta in $SavedGamesRoot)."
        Write-Info "Launch DCS World once, then run this setup again to enable the moving map and parked/flying detection."
        $Summary.Add("DCS export script: no DCS Saved Games folder found")
    }
    foreach ($dcs in $dcsDirs) {
        $name = Split-Path -Leaf $dcs
        $scriptsDir = Join-Path $dcs "Scripts"
        try {
            if (-not (Test-Path $scriptsDir)) { New-Item -ItemType Directory -Path $scriptsDir | Out-Null }
            $target = Join-Path $scriptsDir "CockpitPadExport.lua"
            $same = (Test-Path $target) -and ((Get-FileHash $target).Hash -eq (Get-FileHash $LuaSource).Hash)
            if ($same) {
                Write-Ok "$name : CockpitPadExport.lua already up to date"
            } else {
                Copy-Item -LiteralPath $LuaSource -Destination $target -Force
                Write-Ok "$name : CockpitPadExport.lua copied to $scriptsDir"
            }

            $exportLua = Join-Path $scriptsDir "Export.lua"
            $content = ""
            if (Test-Path $exportLua) { $content = [System.IO.File]::ReadAllText($exportLua) }
            if ($content -match "CockpitPadExport\.lua") {
                Write-Ok "$name : Export.lua already loads CockpitPadExport.lua"
            } else {
                if (Test-Path $exportLua) {
                    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
                    $backup = "$exportLua.$stamp.bak"
                    Copy-Item -LiteralPath $exportLua -Destination $backup
                    Write-Ok "$name : backup created: $(Split-Path -Leaf $backup)"
                }
                $prefix = ""
                if ($content.Length -gt 0 -and -not ($content.EndsWith($LF))) { $prefix = $CRLF }
                $addition = $prefix + "-- CockpitPad Web flight export (moving map, parked/flying detection)" + $CRLF + $ExportLine + $CRLF
                [System.IO.File]::AppendAllText($exportLua, $addition, (New-Object System.Text.UTF8Encoding($false)))
                Write-Ok "$name : CockpitPadExport.lua added to Export.lua"
            }
            $Summary.Add("DCS export script ($name): installed")

            # DCS-BIOS check (read-only)
            $biosLua = Join-Path $scriptsDir "DCS-BIOS\BIOS.lua"
            $exportText = ""
            if (Test-Path $exportLua) { $exportText = [System.IO.File]::ReadAllText($exportLua) }
            if ((Test-Path $biosLua) -or ($exportText -match "DCS-BIOS")) {
                Write-Ok "$name : DCS-BIOS detected"
                $Summary.Add("DCS-BIOS ($name): detected")
            } else {
                Write-Warn2 "$name : DCS-BIOS not detected. Live cockpit telemetry needs DCS-BIOS."
                Write-Info "    Download it from https://github.com/DCS-Skunkworks/dcs-bios/releases and follow its install guide."
                Write-Info "    Demo mode works right away without DCS-BIOS (start with --mode demo)."
                $Summary.Add("DCS-BIOS ($name): not detected (Demo mode still works)")
            }
        } catch {
            Write-Warn2 "$name : DCS setup failed: $($_.Exception.Message)"
            $Summary.Add("DCS export script ($name): failed")
        }
    }
}

# ---------------------------------------------------------------- Firewall
if (-not $SkipFirewall) {
    Write-Step "Windows Firewall (inbound TCP 8080)"
    $rule = $null
    try { $rule = Get-NetFirewallRule -DisplayName $FirewallRuleName -ErrorAction SilentlyContinue } catch { }
    if ($rule) {
        Write-Ok "Firewall rule '$FirewallRuleName' already exists"
        $Summary.Add("Firewall: rule already present")
    } elseif (Ask-YesNo "Allow tablets/phones to connect by adding a firewall rule for TCP 8080 (Private networks)?" $true) {
        $fwCommand = "New-NetFirewallRule -DisplayName '$FirewallRuleName' -Direction Inbound -Protocol TCP -LocalPort 8080 -Action Allow -Profile Private | Out-Null"
        $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
        try {
            if ($isAdmin) {
                Invoke-Expression $fwCommand
            } else {
                Write-Info "Windows will ask for administrator permission..."
                $p = Start-Process -FilePath "powershell.exe" -Verb RunAs -Wait -PassThru -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", $fwCommand)
                if ($p.ExitCode -ne 0) { throw "elevated command exited with code $($p.ExitCode)" }
            }
            $check = Get-NetFirewallRule -DisplayName $FirewallRuleName -ErrorAction SilentlyContinue
            if ($check) {
                Write-Ok "Firewall rule added"
                $Summary.Add("Firewall: rule added")
            } else {
                Write-Warn2 "Firewall rule was not created."
                $Summary.Add("Firewall: rule not created")
            }
        } catch {
            Write-Warn2 "Could not add the firewall rule: $($_.Exception.Message)"
            Write-Info "You can add it later from an Administrator PowerShell:"
            Write-Info "  New-NetFirewallRule -DisplayName '$FirewallRuleName' -Direction Inbound -Protocol TCP -LocalPort 8080 -Action Allow -Profile Private"
            $Summary.Add("Firewall: not added (optional)")
        }
    } else {
        Write-Info "Skipped. If your tablet cannot connect, see the Windows Firewall note in README.md."
        $Summary.Add("Firewall: skipped")
    }
}

# ---------------------------------------------------------------- Shortcut
if (-not $SkipShortcut) {
    Write-Step "Desktop shortcut"
    if ($Standalone) {
        $shortcutTarget = Join-Path $Root "CockpitPadWeb.exe"
    } else {
        $shortcutTarget = Join-Path $Root "start_cockpitpad.bat"
    }
    $usePythonW = $false
    if (-not $Standalone) {
        $pythonW = Join-Path $Root ".venv\Scripts\pythonw.exe"
        if (Test-Path $pythonW) {
            $shortcutTarget = $pythonW
            $usePythonW = $true
        }
    }
    if (-not (Test-Path $shortcutTarget)) {
        Write-Info "Target $(Split-Path -Leaf $shortcutTarget) not found; skipping shortcut."
    } elseif (Ask-YesNo "Create a 'CockpitPad Web' shortcut on your Desktop?" $true) {
        try {
            $desktop = [Environment]::GetFolderPath("Desktop")
            $lnk = Join-Path $desktop "CockpitPad Web.lnk"
            $shell = New-Object -ComObject WScript.Shell
            $sc = $shell.CreateShortcut($lnk)
            $sc.TargetPath = $shortcutTarget
            $sc.WorkingDirectory = $Root
            if ($usePythonW) {
                $sc.Arguments = '"' + (Join-Path $Root "run.py") + '"'
            }
            $shortcutIcon = Join-Path $Root "packaging\cockpitpad.ico"
            if (Test-Path $shortcutIcon) {
                $sc.IconLocation = "$shortcutIcon,0"
            }
            $sc.Description = "CockpitPad Web - Touch cockpit server for DCS World"
            $sc.Save()
            Write-Ok "Shortcut created: $lnk"
            $Summary.Add("Desktop shortcut: created")
        } catch {
            Write-Warn2 "Could not create the shortcut: $($_.Exception.Message)"
        }
    } else {
        Write-Info "Skipped."
    }
}

# ---------------------------------------------------------------- Summary
Write-Host ""
Write-Host "==================== CockpitPad Web setup summary ====================" -ForegroundColor Cyan
foreach ($line in $Summary) { Write-Host "  - $line" }
Write-Host ""
if ($Standalone) {
    Write-Host "  Start CockpitPad Web: double-click CockpitPadWeb.exe" -ForegroundColor Green
} else {
    Write-Host "  Start CockpitPad Web: double-click start_cockpitpad.bat" -ForegroundColor Green
}
Write-Host "  Then open the LAN URL shown in the console on your tablet or phone."
Write-Host "======================================================================"
exit 0
