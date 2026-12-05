<#
.SYNOPSIS
    One-click launcher for Global Scouting Radar (FastAPI CV Matcher on :8088 + Desktop App).
.DESCRIPTION
    1. Resolves the global-scouting-radar repository root (works from repo root OR Desktop).
    2. Checks if FastAPI/Uvicorn is already healthy on http://127.0.0.1:8088/health.
       If not, starts Uvicorn cleanly in the background and logs output to logs\uvicorn.log.
    3. Waits for the /health endpoint to become ready (BAAI/bge-m3 + .npz cache load).
    4. Launches desktop\desktop_app.py (mini-map widget + full map + system tray).
    5. When you quit the desktop app from the system tray, cleanly shuts down Uvicorn
       (only if this launcher started it).
.PARAMETER Reload
    Pass -Reload to run Uvicorn with --reload (for active backend development).
.PARAMETER PullLatest
    Pass -PullLatest to run `git pull --rebase --autostash origin main` before launching.
.PARAMETER Port
    Override the FastAPI port (default: 8088).
.PARAMETER WaitTimeoutSec
    Seconds to wait for Uvicorn /health before launching the desktop app anyway (default: 90).
#>
[CmdletBinding()]
param(
    [switch]$Reload,
    [switch]$PullLatest,
    [int]$Port = 8088,
    [int]$WaitTimeoutSec = 90
)

$ErrorActionPreference = "Stop"

function Resolve-RepoRoot {
    $candidates = @(
        $PSScriptRoot,
        (Join-Path $PSScriptRoot "global-scouting-radar"),
        (Join-Path $env:USERPROFILE "Desktop\global-scouting-radar")
    )
    foreach ($dir in $candidates) {
        if ($dir -and (Test-Path (Join-Path $dir "backend\main.py")) -and (Test-Path (Join-Path $dir "desktop\desktop_app.py"))) {
            return (Resolve-Path $dir).Path
        }
    }
    throw "Could not locate global-scouting-radar repo (expected backend\main.py and desktop\desktop_app.py)."
}

function Test-BackendHealth {
    param([string]$Url)
    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
        return ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 300)
    } catch {
        return $false
    }
}

function Stop-ProcessTree {
    param([int]$ParentPid)
    if ($ParentPid -le 0) { return }
    try {
        $children = Get-CimInstance Win32_Process -Filter "ParentProcessId = $ParentPid" -ErrorAction SilentlyContinue
        foreach ($child in $children) {
            Stop-ProcessTree -ParentPid ([int]$child.ProcessId)
        }
        Stop-Process -Id $ParentPid -Force -ErrorAction SilentlyContinue
    } catch {
        # Ignore if already exited
    }
}

$RepoRoot = Resolve-RepoRoot
$BackendDir = Join-Path $RepoRoot "backend"
$DesktopScript = Join-Path $RepoRoot "desktop\desktop_app.py"
$LogDir = Join-Path $RepoRoot "logs"
$UvicornOutLog = Join-Path $LogDir "uvicorn.out.log"
$UvicornErrLog = Join-Path $LogDir "uvicorn.err.log"
$HealthUrl = "http://127.0.0.1:$Port/health"

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

# Resolve python executable
$PythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $PythonCmd) {
    $PythonCmd = Get-Command py -ErrorAction SilentlyContinue
}
if (-not $PythonCmd) {
    throw "Python executable not found in PATH."
}
$PythonExe = $PythonCmd.Source

Write-Host "====================================================" -ForegroundColor DarkMagenta
Write-Host " Global Scouting Radar — One-Click Launcher" -ForegroundColor White
Write-Host " Repo   : $RepoRoot" -ForegroundColor Gray
Write-Host " API    : http://127.0.0.1:$Port" -ForegroundColor Gray
Write-Host "====================================================" -ForegroundColor DarkMagenta

if ($PullLatest) {
    Write-Host "[Git] Pulling latest cloud feed from origin/main..." -ForegroundColor Cyan
    Push-Location $RepoRoot
    try {
        git pull --rebase --autostash origin main
    } catch {
        Write-Warning "Git pull skipped/failed: $($_.Exception.Message)"
    } finally {
        Pop-Location
    }
}

$UvicornProc = $null
$StartedUvicornHere = $false

try {
    if (Test-BackendHealth -Url $HealthUrl) {
        Write-Host "[API] FastAPI CV Matcher is already running at $HealthUrl" -ForegroundColor Green
    } else {
        Write-Host "[API] Starting Uvicorn on port $Port..." -ForegroundColor Cyan
        $uvicornArgs = @("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "$Port")
        if ($Reload) {
            $uvicornArgs += "--reload"
        }

        $UvicornProc = Start-Process `
            -FilePath $PythonExe `
            -ArgumentList $uvicornArgs `
            -WorkingDirectory $BackendDir `
            -WindowStyle Hidden `
            -RedirectStandardOutput $UvicornOutLog `
            -RedirectStandardError $UvicornErrLog `
            -PassThru

        $StartedUvicornHere = $true

        # Poll /health until ready (BAAI/bge-m3 model load + .npz cache load)
        $deadline = (Get-Date).AddSeconds($WaitTimeoutSec)
        $ready = $false
        $dots = 0
        while ((Get-Date) -lt $deadline) {
            if ($UvicornProc.HasExited) {
                Write-Host ""
                Write-Host "[API ERROR] Uvicorn exited unexpectedly (code $($UvicornProc.ExitCode)). Last log lines:" -ForegroundColor Red
                if (Test-Path $UvicornErrLog) {
                    Get-Content $UvicornErrLog -Tail 25 | ForEach-Object { Write-Host "  $_" -ForegroundColor Yellow }
                }
                throw "Uvicorn failed to start. See $UvicornErrLog"
            }

            if (Test-BackendHealth -Url $HealthUrl) {
                $ready = $true
                break
            }

            $dots++
            if (($dots % 5) -eq 0) {
                Write-Host "." -NoNewline -ForegroundColor DarkGray
            }
            Start-Sleep -Seconds 1
        }
        Write-Host ""

        if ($ready) {
            Write-Host "[API] Ready! FastAPI CV Matcher live at http://127.0.0.1:$Port (PID $($UvicornProc.Id))" -ForegroundColor Green
        } else {
            Write-Warning "[API] Timed out waiting ${WaitTimeoutSec}s for $HealthUrl — launching Desktop App anyway (check $UvicornErrLog)."
        }
    }

    Write-Host "[Desktop] Launching Global Scouting Radar desktop widget & tray..." -ForegroundColor Cyan
    Write-Host "          (Right-click the Windows tray icon -> Quit to close both Desktop & API)" -ForegroundColor DarkGray

    Push-Location $RepoRoot
    try {
        & $PythonExe $DesktopScript
    } finally {
        Pop-Location
    }
}
finally {
    if ($StartedUvicornHere -and $UvicornProc -and -not $UvicornProc.HasExited) {
        Write-Host "[Cleanup] Stopping Uvicorn (PID $($UvicornProc.Id))..." -ForegroundColor Cyan
        Stop-ProcessTree -ParentPid $UvicornProc.Id
        Write-Host "[Cleanup] Done." -ForegroundColor Green
    }
}
