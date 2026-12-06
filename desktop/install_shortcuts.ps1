<#
.SYNOPSIS
    Generates a custom radar icon (desktop\radar.ico) and creates Windows Desktop
    and Start Menu shortcuts for GlobalScoutingRadar.exe.
.EXAMPLE
    .\desktop\install_shortcuts.ps1
    .\desktop\install_shortcuts.ps1 -ForceIcon
    .\desktop\install_shortcuts.ps1 -Uninstall
#>
[CmdletBinding()]
param(
    [string]$AppName = "Global Scouting Radar",
    [string]$ExePath = "",
    [string]$IconPath = "",
    [switch]$ForceIcon,
    [switch]$Uninstall
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DesktopDir = [Environment]::GetFolderPath("Desktop")
$StartMenuAppDir = Join-Path ([Environment]::GetFolderPath("Programs")) $AppName

$DesktopLnk = Join-Path $DesktopDir "$AppName.lnk"
$StartMenuLnk = Join-Path $StartMenuAppDir "$AppName.lnk"

if ($Uninstall) {
    foreach ($lnk in @($DesktopLnk, $StartMenuLnk)) {
        if (Test-Path $lnk) {
            Remove-Item -Path $lnk -Force
            Write-Host "Removed shortcut: $lnk"
        }
    }
    if ((Test-Path $StartMenuAppDir) -and -not (Get-ChildItem -Path $StartMenuAppDir -Force)) {
        Remove-Item -Path $StartMenuAppDir -Force
        Write-Host "Removed empty Start Menu folder: $StartMenuAppDir"
    }
    Write-Host "Uninstall complete."
    exit 0
}

function New-RadarIconFile {
    param([Parameter(Mandatory = $true)][string]$OutFile)

    Add-Type -AssemblyName System.Drawing

    $sizes = @(256, 64, 48, 32, 16)
    $frames = New-Object System.Collections.Generic.List[object]

    foreach ($sz in $sizes) {
        $bmp = New-Object System.Drawing.Bitmap($sz, $sz, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
        $g = [System.Drawing.Graphics]::FromImage($bmp)
        $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
        $g.Clear([System.Drawing.Color]::Transparent)

        $pad = [float]([Math]::Max(1.0, $sz * 0.04))
        $d = [float]($sz - 2.0 * $pad)
        $cx = [float]($sz / 2.0)
        $cy = [float]($sz / 2.0)
        $r = [float]($d / 2.0)

        # Base dark slate radar dial
        $bgBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 13, 13, 22))
        $g.FillEllipse($bgBrush, $pad, $pad, $d, $d)

        # Emerald radar sweep wedge (-65 deg to -5 deg)
        $sweepBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(88, 16, 185, 129))
        $g.FillPie($sweepBrush, $pad, $pad, $d, $d, [float]-65, [float]60)

        # Crosshairs
        $crossW = [float]([Math]::Max(1.0, $sz * 0.015))
        $crossPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(72, 148, 163, 184), $crossW)
        $g.DrawLine($crossPen, $cx, [float]($pad + $sz * 0.06), $cx, [float]($sz - $pad - $sz * 0.06))
        $g.DrawLine($crossPen, [float]($pad + $sz * 0.06), $cy, [float]($sz - $pad - $sz * 0.06), $cy)

        # Concentric radar rings (inner cyan, mid indigo, outer violet)
        $ringW = [float]([Math]::Max(1.0, $sz * 0.022))
        $innerPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(145, 34, 211, 238), $ringW)
        $midPen   = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(170, 124, 58, 237), $ringW)
        $outerW   = [float]([Math]::Max(1.4, $sz * 0.042))
        $outerPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 124, 58, 237), $outerW)

        foreach ($pair in @(@(0.35, $innerPen), @(0.68, $midPen))) {
            $rf = [float]($r * $pair[0])
            $g.DrawEllipse($pair[1], [float]($cx - $rf), [float]($cy - $rf), [float](2.0 * $rf), [float](2.0 * $rf))
        }
        $g.DrawEllipse($outerPen, $pad, $pad, $d, $d)

        # Leading sweep needle
        $needleW = [float]([Math]::Max(1.2, $sz * 0.028))
        $needlePen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(245, 52, 211, 153), $needleW)
        $ang = -65.0 * [Math]::PI / 180.0
        $nx = [float]($cx + ($r * 0.92) * [Math]::Cos($ang))
        $ny = [float]($cy + ($r * 0.92) * [Math]::Sin($ang))
        $g.DrawLine($needlePen, $cx, $cy, $nx, $ny)

        # Target club blips (emerald + gold match pin)
        $blipR1 = [float]([Math]::Max(1.8, $sz * 0.065))
        $blipR2 = [float]([Math]::Max(1.5, $sz * 0.052))
        $emeraldBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 52, 211, 153))
        $goldBrush    = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 251, 191, 36))
        $cyanBrush    = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 34, 211, 238))

        $b1x = [float]($cx + $r * 0.42); $b1y = [float]($cy - $r * 0.40)
        $g.FillEllipse($emeraldBrush, [float]($b1x - $blipR1), [float]($b1y - $blipR1), [float](2.0 * $blipR1), [float](2.0 * $blipR1))

        $b2x = [float]($cx - $r * 0.44); $b2y = [float]($cy + $r * 0.24)
        $g.FillEllipse($goldBrush, [float]($b2x - $blipR2), [float]($b2y - $blipR2), [float](2.0 * $blipR2), [float](2.0 * $blipR2))

        $cDot = [float]([Math]::Max(1.5, $sz * 0.048))
        $g.FillEllipse($cyanBrush, [float]($cx - $cDot), [float]($cy - $cDot), [float](2.0 * $cDot), [float](2.0 * $cDot))

        $ms = New-Object System.IO.MemoryStream
        $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png)
        $frames.Add([PSCustomObject]@{ Size = $sz; Bytes = $ms.ToArray() })

        $ms.Dispose()
        foreach ($obj in @($bgBrush, $sweepBrush, $crossPen, $innerPen, $midPen, $outerPen, $needlePen, $emeraldBrush, $goldBrush, $cyanBrush, $g, $bmp)) {
            $obj.Dispose()
        }
    }

    $outDir = Split-Path -Path $OutFile -Parent
    if ($outDir -and -not (Test-Path $outDir)) {
        New-Item -ItemType Directory -Path $outDir -Force | Out-Null
    }

    $fs = [System.IO.File]::Create($OutFile)
    $bw = New-Object System.IO.BinaryWriter($fs)
    try {
        # ICO header: Reserved(0), Type(1 = ICO), ImageCount
        $bw.Write([UInt16]0)
        $bw.Write([UInt16]1)
        $bw.Write([UInt16]$frames.Count)

        $offset = [UInt32](6 + 16 * $frames.Count)
        foreach ($fr in $frames) {
            $dim = if ($fr.Size -ge 256) { [byte]0 } else { [byte]$fr.Size }
            $bw.Write($dim)                          # Width
            $bw.Write($dim)                          # Height
            $bw.Write([byte]0)                       # Color palette count
            $bw.Write([byte]0)                       # Reserved
            $bw.Write([UInt16]1)                     # Color planes
            $bw.Write([UInt16]32)                    # Bits per pixel
            $bw.Write([UInt32]$fr.Bytes.Length)      # Image byte size
            $bw.Write($offset)                       # File offset
            $offset += [UInt32]$fr.Bytes.Length
        }
        foreach ($fr in $frames) {
            $bw.Write($fr.Bytes)
        }
    }
    finally {
        $bw.Dispose()
        $fs.Dispose()
    }
}

# 1. Resolve executable path (--onedir default, fallback to --onefile)
if (-not $ExePath) {
    $candidates = @(
        (Join-Path $RepoRoot "dist\GlobalScoutingRadar\GlobalScoutingRadar.exe"),
        (Join-Path $RepoRoot "dist\GlobalScoutingRadar.exe")
    )
    foreach ($cand in $candidates) {
        if (Test-Path $cand) { $ExePath = $cand; break }
    }
}

if (-not $ExePath -or -not (Test-Path $ExePath)) {
    throw "Executable not found. Build it first with: python desktop\build_desktop_exe.py --clean"
}
$ResolvedExe = (Resolve-Path $ExePath).Path
$WorkDir = Split-Path -Path $ResolvedExe -Parent

# 2. Resolve or generate desktop\radar.ico
if (-not $IconPath) {
    $IconPath = Join-Path $RepoRoot "desktop\radar.ico"
}
if ($ForceIcon -or -not (Test-Path $IconPath)) {
    New-RadarIconFile -OutFile $IconPath
    Write-Host "Generated custom multi-size radar icon: $IconPath"
}
$ResolvedIcon = (Resolve-Path $IconPath).Path

# 3. Create Desktop & Start Menu shortcuts via WScript.Shell
if (-not (Test-Path $StartMenuAppDir)) {
    New-Item -ItemType Directory -Path $StartMenuAppDir -Force | Out-Null
}

$wsh = New-Object -ComObject WScript.Shell
try {
    foreach ($lnkPath in @($DesktopLnk, $StartMenuLnk)) {
        $sc = $wsh.CreateShortcut($lnkPath)
        $sc.TargetPath = $ResolvedExe
        $sc.WorkingDirectory = $WorkDir
        $sc.IconLocation = "$ResolvedIcon,0"
        $sc.Description = "Global Football Scouting & Analysis Radar"
        $sc.WindowStyle = 1
        $sc.Save()
        Write-Host "Created shortcut: $lnkPath"
    }
}
finally {
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($wsh)
}

# Notify Windows Explorer to refresh shell icons immediately
try {
    Add-Type -Namespace Win32 -Name ShellNotify -MemberDefinition @"
[System.Runtime.InteropServices.DllImport("shell32.dll")]
public static extern void SHChangeNotify(int wEventId, uint uFlags, System.IntPtr dwItem1, System.IntPtr dwItem2);
"@ -ErrorAction SilentlyContinue
    [Win32.ShellNotify]::SHChangeNotify(0x08000000, 0x0000, [IntPtr]::Zero, [IntPtr]::Zero)
} catch {}

Write-Host ""
Write-Host "Installation complete!" -ForegroundColor Green
Write-Host "  Target : $ResolvedExe"
Write-Host "  Icon   : $ResolvedIcon"