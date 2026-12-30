<#
.SYNOPSIS
    One-command Windows release pipeline for Global Scouting Radar.
.DESCRIPTION
    1. Runs pytest integrity gate (pre-flight).
    2. Enriches data\opportunities.json via registry_tools\jd_intelligence.py (+ optional Tier-2 merge).
    3. Exports data\market_telemetry.json and data\seasonal_hiring.json from data\scouting_history.db.
    4. Re-validates freshly generated JSON feeds with pytest.
    5. Stops any running GlobalScoutingRadar.exe and rebuilds dist\GlobalScoutingRadar.exe with radar.ico.
    6. Refreshes Desktop & Start Menu Windows shortcuts and flushes Explorer's shell icon cache.
.EXAMPLE
    .\scripts\release_desktop.ps1
    .\scripts\release_desktop.ps1 -SkipFetch -LaunchAfter
    .\scripts\release_desktop.ps1 -IncludeTier2 -SyncAndroid -LaunchAfter
#>
[CmdletBinding()]
param(
    [switch]$SkipFetch,
    [switch]$IncludeTier2,
    [switch]$SkipPytest,
    [switch]$SyncAndroid,
    [switch]$LaunchAfter,
    [string]$EntryScript = "",
    [string]$IconPath = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$sw = [System.Diagnostics.Stopwatch]::StartNew()
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $RepoRoot

function Write-Step([int]$Num, [int]$Total, [string]$Msg) {
    Write-Host ""
    Write-Host ("[{0}/{1}] {2}" -f $Num, $Total, $Msg) -ForegroundColor Cyan
}

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)][string]$Exe,
        [string[]]$ArgsList = @(),
        [string]$Label = ""
    )
    if ($Label) { Write-Host ("  -> {0}" -f $Label) -ForegroundColor DarkGray }
    & $Exe @ArgsList
    if ($LASTEXITCODE -ne 0) {
        throw ("Command failed (exit code {0}): {1} {2}" -f $LASTEXITCODE, $Exe, ($ArgsList -join " "))
    }
}

function Resolve-PythonExe {
    $venvCandidates = @(
        (Join-Path $RepoRoot ".venv\Scripts\python.exe"),
        (Join-Path $RepoRoot "venv\Scripts\python.exe")
    )
    foreach ($v in $venvCandidates) {
        if (Test-Path $v) { return $v }
    }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    throw "Python executable not found in .venv, venv, or PATH."
}

function Resolve-DesktopEntry([string]$Override) {
    if ($Override) {
        $p = if ([System.IO.Path]::IsPathRooted($Override)) { $Override } else { Join-Path $RepoRoot $Override }
        if (-not (Test-Path $p)) { throw "Specified -EntryScript not found: $p" }
        return (Resolve-Path $p).Path
    }
    $candidates = @(
        "desktop_app.py",
        "scripts\desktop_app.py",
        "scripts\launch_desktop.py",
        "desktop\app.py",
        "desktop\main.py",
        "global_scouting_radar.py",
        "app.py"
    )
    foreach ($rel in $candidates) {
        $full = Join-Path $RepoRoot $rel
        if (Test-Path $full) { return (Resolve-Path $full).Path }
    }
    # Auto-scan for any local .py file importing pywebview
    $hit = Get-ChildItem -Path $RepoRoot -Filter "*.py" -Recurse -ErrorAction SilentlyContinue |
        Where-Object {
            $_.FullName -notmatch "\\(\.venv|venv|build|dist|mobile|node_modules|__pycache__)\\" -and
            (Select-String -Path $_.FullName -Pattern "import\s+webview|from\s+webview\s+import" -Quiet)
        } |
        Select-Object -First 1
    if ($hit) { return $hit.FullName }
    throw "Could not auto-detect the pywebview desktop entrypoint script. Pass -EntryScript '<relative-path.py>'."
}

function Resolve-OrBuild-RadarIco([string]$Override, [string]$PythonExe) {
    if ($Override) {
        $p = if ([System.IO.Path]::IsPathRooted($Override)) { $Override } else { Join-Path $RepoRoot $Override }
        if (-not (Test-Path $p)) { throw "Specified -IconPath not found: $p" }
        return (Resolve-Path $p).Path
    }
    $candidates = @(
        "assets\radar.ico",
        "frontend\icons\radar.ico",
        "scripts\radar.ico",
        "desktop\radar.ico",
        "radar.ico"
    )
    foreach ($rel in $candidates) {
        $full = Join-Path $RepoRoot $rel
        if (Test-Path $full) { return (Resolve-Path $full).Path }
    }
    $hit = Get-ChildItem -Path $RepoRoot -Filter "radar.ico" -Recurse -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch "\\(build|dist|node_modules|\.git)\\" } |
        Select-Object -First 1
    if ($hit) { return $hit.FullName }

    # Auto-generate multi-resolution assets\radar.ico via Pillow if not present
    $outIco = Join-Path $RepoRoot "assets\radar.ico"
    New-Item -ItemType Directory -Path (Split-Path -Parent $outIco) -Force | Out-Null
    Write-Host "  radar.ico not found -- generating multi-resolution assets\radar.ico via Pillow..." -ForegroundColor Yellow

    $genPy = @"
from pathlib import Path
from PIL import Image
root = Path(r"$RepoRoot")
out_ico = Path(r"$outIco")
png_candidates = [
    root / "frontend" / "icons" / "icon-512.png",
    root / "frontend" / "icons" / "icon-192.png",
]
src_png = next((p for p in png_candidates if p.exists()), None)
if src_png is not None:
    im = Image.open(src_png).convert("RGBA")
else:
    import sys
    sys.path.insert(0, str(root / "scripts"))
    import sync_android_assets as saa
    im = saa.draw_radar_png(512, round_mask=False, foreground_only=False)
im.save(out_ico, format="ICO", sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
print(f"Generated {out_ico}")
"@
    $genPy | & $PythonExe -
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $outIco)) {
        throw "Failed to generate radar.ico. Pass -IconPath '<path-to-radar.ico>'."
    }
    return (Resolve-Path $outIco).Path
}

function Refresh-ShellIconCache {
    try {
        if (-not ("GsrShellNotify" -as [type])) {
            Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class GsrShellNotify {
    [DllImport("shell32.dll")]
    public static extern void SHChangeNotify(uint wEventId, uint uFlags, IntPtr dwItem1, IntPtr dwItem2);
}
"@
        }
        [GsrShellNotify]::SHChangeNotify(0x08000000, 0x0000, [IntPtr]::Zero, [IntPtr]::Zero)
    } catch {
        Write-Warning "Shell icon cache refresh skipped: $($_.Exception.Message)"
    }
}

try {
    $python = Resolve-PythonExe
    $totalSteps = 6
    Write-Host "=== Global Scouting Radar -- Windows Desktop Release Pipeline ===" -ForegroundColor Magenta
    Write-Host ("Repo   : {0}" -f $RepoRoot)
    Write-Host ("Python : {0}" -f $python)

    # -------------------------------------------------------------------------
    # Step 1: Pre-flight pytest integrity gate
    # -------------------------------------------------------------------------
    Write-Step 1 $totalSteps "Running pytest integrity gate (pre-flight)"
    if ($SkipPytest) {
        Write-Host "  Skipped (-SkipPytest)." -ForegroundColor Yellow
    } else {
        Invoke-Checked $python @("-m", "pytest", "-v", "tests/test_radar_integrity.py") "pytest tests/test_radar_integrity.py"
Invoke-Checked $python @("-m", "pytest", "-v", "tests/test_ui_runtime_smoke.py") "pytest Playwright UI runtime smoke suite"
    }

    # -------------------------------------------------------------------------
    # Step 2: Enrich opportunities.json (+ optional Tier-2 refresh)
    # -------------------------------------------------------------------------
    Write-Step 2 $totalSteps "Enriching data\opportunities.json with structured JD intelligence"
    $jdArgs = @("registry_tools/jd_intelligence.py", "--enrich-live")
    if ($SkipFetch) { $jdArgs += "--no-fetch" }
    Invoke-Checked $python $jdArgs ("python " + ($jdArgs -join " "))

    if ($IncludeTier2) {
        Invoke-Checked $python @("registry_tools/ecosystem_scraper.py", "--merge") "Refreshing Tier-2 vendors, agencies & federations"
    }

    # -------------------------------------------------------------------------
    # Step 3: Export market_telemetry.json & seasonal_hiring.json
    # -------------------------------------------------------------------------
    Write-Step 3 $totalSteps "Exporting data\market_telemetry.json & data\seasonal_hiring.json"
    Invoke-Checked $python @("registry_tools/export_market_telemetry.py") "Exporting market_telemetry.json"
    Invoke-Checked $python @("registry_tools/export_seasonal_hiring.py") "Exporting seasonal_hiring.json"

    if ($SyncAndroid -and (Test-Path (Join-Path $RepoRoot "scripts\sync_android_assets.py"))) {
        Invoke-Checked $python @("scripts/sync_android_assets.py") "Syncing mobile/www assets"
    }

    if (-not $SkipPytest) {
        Invoke-Checked $python @("-m", "pytest", "-q", "tests/test_radar_integrity.py") "Post-export integrity validation"
    }

    # -------------------------------------------------------------------------
    # Step 4: Stop running desktop instance & resolve entrypoint + radar.ico
    # -------------------------------------------------------------------------
    Write-Step 4 $totalSteps "Preparing PyInstaller build inputs & stopping running instances"
    $running = Get-Process -Name "GlobalScoutingRadar" -ErrorAction SilentlyContinue
    if ($running) {
        Write-Host "  Closing active GlobalScoutingRadar.exe process(es)..." -ForegroundColor Yellow
        $running | Stop-Process -Force
        Start-Sleep -Milliseconds 800
    }

    $entryFull = Resolve-DesktopEntry $EntryScript
    $icoFull   = Resolve-OrBuild-RadarIco $IconPath $python
    Write-Host ("  Entry  : {0}" -f $entryFull) -ForegroundColor Green
    Write-Host ("  Icon   : {0}" -f $icoFull) -ForegroundColor Green

    & $python -m PyInstaller --version *> $null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  PyInstaller not found -- installing via pip..." -ForegroundColor Yellow
        Invoke-Checked $python @("-m", "pip", "install", "--quiet", "pyinstaller") "pip install pyinstaller"
    }

    # -------------------------------------------------------------------------
    # Step 5: Rebuild GlobalScoutingRadar.exe with radar.ico
    # -------------------------------------------------------------------------
    Write-Step 5 $totalSteps "Rebuilding dist\GlobalScoutingRadar.exe with radar.ico"
    $pyiArgs = @(
        "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name", "GlobalScoutingRadar",
        "--icon", $icoFull,
        "--add-data", "frontend;frontend"
    )
    $runtimeDataFiles = @(
        "opportunities.json",
        "coverage_summary.json",
        "regional_purchasing_power.geojson",
        "regional_purchasing_power.js",
        "market_telemetry.json",
        "seasonal_hiring.json",
        "region_profiles.json"
    )
    foreach ($df in $runtimeDataFiles) {
        $srcDf = Join-Path $RepoRoot ("data\" + $df)
        if (Test-Path $srcDf) {
            $pyiArgs += @("--add-data", ("data\" + $df + ";data"))
        }
    }
    if (Test-Path (Join-Path $RepoRoot "assets")) {
        $pyiArgs += @("--add-data", "assets;assets")
    }
    # Bundle pywebview platform backends & WebView2Loader cleanly when installed
    & $python -c "import webview" *> $null
    if ($LASTEXITCODE -eq 0) {
        $pyiArgs += @("--collect-all", "webview")
    }
    $pyiArgs += $entryFull

    Invoke-Checked $python $pyiArgs "PyInstaller --onefile --windowed --icon radar.ico"

    $exePath = Join-Path $RepoRoot "dist\GlobalScoutingRadar.exe"
    if (-not (Test-Path $exePath)) {
        throw "Build completed without error, but expected binary not found at: $exePath"
    }
    $exeInfo = Get-Item $exePath
    Write-Host ("  Built  : {0} ({1:N2} MB)" -f $exePath, ($exeInfo.Length / 1MB)) -ForegroundColor Green

    # -------------------------------------------------------------------------
    # Step 6: Refresh Desktop & Start Menu shortcuts + Explorer icon cache
    # -------------------------------------------------------------------------
    Write-Step 6 $totalSteps "Refreshing Windows Desktop & Start Menu shortcuts"
    $wsh = New-Object -ComObject WScript.Shell
    $shortcutTargets = @(
        (Join-Path ([Environment]::GetFolderPath("Desktop")) "Global Scouting Radar.lnk"),
        (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Global Scouting Radar.lnk")
    )

    foreach ($lnkPath in $shortcutTargets) {
        $lnkDir = Split-Path -Parent $lnkPath
        if (-not (Test-Path $lnkDir)) {
            New-Item -ItemType Directory -Path $lnkDir -Force | Out-Null
        }
        $sc = $wsh.CreateShortcut($lnkPath)
        $sc.TargetPath       = $exePath
        $sc.WorkingDirectory = $RepoRoot
        $sc.IconLocation     = ("{0},0" -f $icoFull)
        $sc.Description      = "Global Football Scouting & Analysis Radar"
        $sc.WindowStyle      = 1
        $sc.Save()
        Write-Host ("  [OK] {0}" -f $lnkPath) -ForegroundColor Green
    }

    Refresh-ShellIconCache

    $sw.Stop()
    Write-Host ""
    Write-Host ("=== RELEASE COMPLETE in {0:N1}s ===" -f $sw.Elapsed.TotalSeconds) -ForegroundColor Green
    Write-Host ("  Executable : {0}" -f $exePath)
    Write-Host ("  Icon       : {0}" -f $icoFull)
    Write-Host "  Feeds      : data\opportunities.json, data\market_telemetry.json, data\seasonal_hiring.json"

    $wvDefault = Join-Path $env:APPDATA "GlobalScoutingRadar\webview_storage\EBWebView\Default"
    foreach ($sub in @("Cache", "Code Cache", "Service Worker")) {
        $target = Join-Path $wvDefault $sub
        if (Test-Path $target) {
            Remove-Item $target -Recurse -Force -ErrorAction SilentlyContinue
        }
    }

    if ($LaunchAfter) {
        Write-Host "  Launching GlobalScoutingRadar.exe..." -ForegroundColor Cyan
        Start-Process -FilePath $exePath -WorkingDirectory $RepoRoot
    }
} finally {
    Pop-Location
}
