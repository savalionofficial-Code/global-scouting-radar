#!/usr/bin/env python3
"""
Global Scouting Radar -- Windows Standalone Executable Builder (PyInstaller)
============================================================================
Bundles desktop/desktop_app.py with:
  - frontend/global-scouting-map.html + all 8 modular JS files
    (coverage-health.js + the 7 decision-suite modules)
  - data/opportunities.json, data/regional_purchasing_power.geojson,
    data/regional_purchasing_power.js, and optional audit/coverage JSONs
  - pywebview Edge WebView2 runtime bindings (--collect-all webview)

Usage:
  python desktop/build_desktop_exe.py            # fast --onedir bundle (recommended)
  python desktop/build_desktop_exe.py --onefile  # single portable .exe
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESKTOP_ENTRY = ROOT / "desktop" / "desktop_app.py"
FRONTEND_DIR = ROOT / "frontend"
DATA_DIR = ROOT / "data"

REQUIRED_FRONTEND = [
    "global-scouting-map.html",
    "coverage-health.js",
    "purchasing-power-overlay.js",
    "decision-suite.js",
    "application-crm.js",
    "urgency-signals.js",
    "commute-radius.js",
    "priority-ranker.js",
    "stack-lang-filter.js",
]

REQUIRED_DATA = [
    "opportunities.json",
    "regional_purchasing_power.geojson",
    "regional_purchasing_power.js",
]

OPTIONAL_DATA = [
    "coverage_health.json",
    "audit_report.json",
    "clubs_registry.json",
]


def verify_inputs() -> list[tuple[Path, str]]:
    missing = []
    bundle_pairs: list[tuple[Path, str]] = []

    for fname in REQUIRED_FRONTEND:
        fp = FRONTEND_DIR / fname
        if not fp.exists():
            missing.append(f"frontend/{fname}")
        else:
            bundle_pairs.append((fp, "frontend"))

    seen_frontend = {FRONTEND_DIR / f for f in REQUIRED_FRONTEND}
    for extra in sorted(FRONTEND_DIR.iterdir()):
        if extra.is_file() and extra not in seen_frontend and extra.suffix.lower() not in (".bak", ".tmp"):
            bundle_pairs.append((extra, "frontend"))

    for dname in REQUIRED_DATA:
        dp = DATA_DIR / dname
        if not dp.exists():
            missing.append(f"data/{dname}")
        else:
            bundle_pairs.append((dp, "data"))

    for dname in OPTIONAL_DATA:
        dp = DATA_DIR / dname
        if dp.exists():
            bundle_pairs.append((dp, "data"))

    if missing:
        raise SystemExit(
            "Build aborted -- missing required asset(s):\n  - " + "\n  - ".join(missing)
        )
    return bundle_pairs


def build(onefile: bool, clean: bool, name: str) -> None:
    if shutil.which("pyinstaller") is None:
        chk = subprocess.run([sys.executable, "-m", "PyInstaller", "--version"], capture_output=True, text=True)
        if chk.returncode != 0:
            raise SystemExit("PyInstaller is not installed. Run: pip install pyinstaller")

    pairs = verify_inputs()
    sep = ";" if os.name == "nt" else ":"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--windowed",
        "--name",
        name,
        "--onefile" if onefile else "--onedir",
        "--collect-all",
        "webview",
        "--hidden-import",
        "pystray._win32",
        "--hidden-import",
        "PIL.Image",
        "--hidden-import",
        "PIL.ImageDraw",
        "--distpath",
        str(ROOT / "dist"),
        "--workpath",
        str(ROOT / "build" / "pyinstaller"),
        "--specpath",
        str(ROOT / "desktop"),
    ]
    if clean:
        cmd.append("--clean")

    for ico in (ROOT / "desktop" / "radar.ico", ROOT / "frontend" / "favicon.ico"):
        if ico.exists():
            cmd.extend(["--icon", str(ico)])
            break

    for src, dest in pairs:
        cmd.extend(["--add-data", f"{src}{sep}{dest}"])

    cmd.append(str(DESKTOP_ENTRY))

    print(f"Packaging {name} ({'single-file .exe' if onefile else 'onedir bundle'}) with {len(pairs)} bundled assets:")
    for src, dest in pairs:
        print(f"  + {src.relative_to(ROOT).as_posix()} -> {dest}/")

    print("\nRunning PyInstaller...")
    subprocess.run(cmd, cwd=ROOT, check=True)

    if onefile:
        out = ROOT / "dist" / f"{name}.exe"
        print(f"\nBUILD COMPLETE: {out} ({out.stat().st_size / (1024 * 1024):.1f} MB)")
    else:
        out_dir = ROOT / "dist" / name
        exe_path = out_dir / f"{name}.exe"
        internal = out_dir / "_internal"
        base_check = internal if (internal / "frontend").exists() else out_dir
        bundled_js = sorted(p.name for p in (base_check / "frontend").glob("*.js"))
        bundled_data = sorted(p.name for p in (base_check / "data").iterdir())
        print(f"\nBUILD COMPLETE: {exe_path}")
        print(f"  Verified bundled JS ({len(bundled_js)}): {', '.join(bundled_js)}")
        print(f"  Verified bundled data ({len(bundled_data)}): {', '.join(bundled_data)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Package Global Scouting Radar Windows Desktop App.")
    ap.add_argument("--onefile", action="store_true", help="Build a single portable .exe instead of --onedir folder.")
    ap.add_argument("--clean", action="store_true", help="Clean PyInstaller cache before building.")
    ap.add_argument("--name", default="GlobalScoutingRadar", help="Executable name (default: GlobalScoutingRadar).")
    args = ap.parse_args()
    build(onefile=args.onefile, clean=args.clean, name=args.name)