#!/usr/bin/env python3
"""
Global Scouting Radar -- Android Capacitor Asset, Icon & Signing Sync
=====================================================================
1. Mirrors frontend/ and required data/ feeds into mobile/www/.
2. Generates mobile/www/index.html with capacitor-bridge.js injected in <head>.
3. If mobile/android/ exists, stamps custom adaptive radar launcher icons
   across mipmap-mdpi..xxxhdpi and configures a dark #0d0d14 theme.
4. Injects env-driven release signingConfig + dynamic versionCode/versionName
   into mobile/android/app/build.gradle safely for Gradle 8.11 / Groovy.
"""
from __future__ import annotations

import math
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"
DATA_DIR = ROOT / "data"
MOBILE_DIR = ROOT / "mobile"
WWW_DIR = MOBILE_DIR / "www"
ANDROID_RES_DIR = MOBILE_DIR / "android" / "app" / "src" / "main" / "res"

DATA_FILES = [
    "opportunities.json",
    "regional_purchasing_power.geojson",
    "regional_purchasing_power.js",
    "coverage_health.json",
    "market_telemetry.json",
    "seasonal_hiring.json",
    "region_profiles.json",
]

SKIP_EXTS = {".bak", ".tmp", ".map"}


def sync_www() -> None:
    if WWW_DIR.exists():
        shutil.rmtree(WWW_DIR)
    WWW_DIR.mkdir(parents=True, exist_ok=True)
    (WWW_DIR / "data").mkdir(parents=True, exist_ok=True)

    copied_fe = 0
    for item in FRONTEND_DIR.rglob("*"):
        if item.is_dir():
            continue
        if item.suffix.lower() in SKIP_EXTS or item.name == "sw.js":
            continue
        rel = item.relative_to(FRONTEND_DIR)
        dest = WWW_DIR / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, dest)
        copied_fe += 1

    bridge_src = MOBILE_DIR / "capacitor-bridge.js"
    if not bridge_src.exists():
        raise SystemExit(f"Missing {bridge_src}")
    shutil.copy2(bridge_src, WWW_DIR / "capacitor-bridge.js")

    copied_data = []
    vendor_src = FRONTEND_DIR / "vendor"
    if vendor_src.exists():
        vendor_dst = WWW_DIR / "vendor"
        vendor_dst.mkdir(parents=True, exist_ok=True)
        for vf in vendor_src.iterdir():
            if vf.is_file():
                shutil.copy2(vf, vendor_dst / vf.name)

    for fname in DATA_FILES:
        src = DATA_DIR / fname
        if src.exists():
            shutil.copy2(src, WWW_DIR / "data" / fname)
            copied_data.append(fname)

    src_html = FRONTEND_DIR / "global-scouting-map.html"
    if not src_html.exists():
        raise SystemExit(f"Missing {src_html}")
    html = src_html.read_text(encoding="utf-8")
    bridge_tag = '  <script src="capacitor-bridge.js"></script>\n</head>'
    if "</head>" in html and "capacitor-bridge.js" not in html:
        html = html.replace("</head>", bridge_tag, 1)

    (WWW_DIR / "index.html").write_text(html, encoding="utf-8", newline="\n")
    (WWW_DIR / "global-scouting-map.html").write_text(html, encoding="utf-8", newline="\n")

    print(f"Synced mobile/www/: {copied_fe} frontend files + {len(copied_data)} data files ({', '.join(copied_data)}).")


def draw_radar_png(size: int, round_mask: bool = False, foreground_only: bool = False):
    from PIL import Image, ImageDraw

    ss = size * 2
    bg = (0, 0, 0, 0) if (round_mask or foreground_only) else (13, 13, 22, 255)
    im = Image.new("RGBA", (ss, ss), bg)
    draw = ImageDraw.Draw(im, "RGBA")

    pad = int(ss * (0.18 if foreground_only else 0.05))
    d = ss - 2 * pad
    cx = ss / 2.0
    cy = ss / 2.0
    r = d / 2.0
    box = (pad, pad, pad + d, pad + d)

    draw.ellipse(box, fill=(13, 13, 22, 255))
    draw.pieslice(box, start=-65, end=-5, fill=(16, 185, 129, 96))

    cw = max(2, int(ss * 0.012))
    inset = int(ss * 0.05)
    draw.line((cx, pad + inset, cx, ss - pad - inset), fill=(148, 163, 184, 72), width=cw)
    draw.line((pad + inset, cy, ss - pad - inset, cy), fill=(148, 163, 184, 72), width=cw)

    rw = max(2, int(ss * 0.018))
    ow = max(3, int(ss * 0.034))
    for frac, color in ((0.35, (34, 211, 238, 165)), (0.68, (124, 58, 237, 190))):
        rf = r * frac
        draw.ellipse((cx - rf, cy - rf, cx + rf, cy + rf), outline=color, width=rw)
    draw.ellipse(box, outline=(124, 58, 237, 255), width=ow)

    nw = max(3, int(ss * 0.022))
    ang = math.radians(-65.0)
    nx = cx + (r * 0.92) * math.cos(ang)
    ny = cy + (r * 0.92) * math.sin(ang)
    draw.line((cx, cy, nx, ny), fill=(52, 211, 153, 245), width=nw)

    for bx, by, br, col in [
        (cx + r * 0.42, cy - r * 0.40, r * 0.12, (52, 211, 153, 255)),
        (cx - r * 0.44, cy + r * 0.24, r * 0.10, (251, 191, 36, 255)),
        (cx, cy, r * 0.085, (34, 211, 238, 255)),
    ]:
        draw.ellipse((bx - br, by - br, bx + br, by + br), fill=col)

    return im.resize((size, size), Image.Resampling.LANCZOS)


def stamp_android_resources() -> None:
    if not ANDROID_RES_DIR.exists():
        print("mobile/android/ not generated yet -- skipping native mipmap icon stamping.")
        return

    try:
        import PIL  # noqa: F401
    except ImportError:
        print("Pillow not installed -- skipping custom Android mipmap icons.")
        return

    densities = {
        "mipmap-mdpi": (48, 108),
        "mipmap-hdpi": (72, 162),
        "mipmap-xhdpi": (96, 216),
        "mipmap-xxhdpi": (144, 324),
        "mipmap-xxxhdpi": (192, 432),
    }
    for folder, (legacy_px, fg_px) in densities.items():
        dpath = ANDROID_RES_DIR / folder
        dpath.mkdir(parents=True, exist_ok=True)
        draw_radar_png(legacy_px, round_mask=False, foreground_only=False).save(dpath / "ic_launcher.png", optimize=True)
        draw_radar_png(legacy_px, round_mask=True, foreground_only=False).save(dpath / "ic_launcher_round.png", optimize=True)
        draw_radar_png(fg_px, round_mask=False, foreground_only=True).save(dpath / "ic_launcher_foreground.png", optimize=True)

    values_dir = ANDROID_RES_DIR / "values"
    values_dir.mkdir(parents=True, exist_ok=True)
    (values_dir / "ic_launcher_background.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<resources>\n'
        '    <color name="ic_launcher_background">#0d0d14</color>\n'
        '</resources>\n',
        encoding="utf-8",
        newline="\n",
    )
    (values_dir / "colors.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<resources>\n'
        '    <color name="colorPrimary">#0d0d14</color>\n'
        '    <color name="colorPrimaryDark">#0d0d14</color>\n'
        '    <color name="colorAccent">#7c3aed</color>\n'
        '</resources>\n',
        encoding="utf-8",
        newline="\n",
    )
    print("Stamped custom radar adaptive icons & dark #0d0d14 theme into mobile/android/app/src/main/res/.")


def configure_android_signing() -> None:
    """Injects env-driven release signingConfig + dynamic versionCode/versionName into build.gradle."""
    gradle_path = MOBILE_DIR / "android" / "app" / "build.gradle"
    if not gradle_path.exists():
        print("mobile/android/app/build.gradle not found -- skipping signing config.")
        return

    gtxt = gradle_path.read_text(encoding="utf-8")
    changed = False

    if "// GSR_DYNAMIC_VERSION" not in gtxt:
        version_header = (
            "// GSR_DYNAMIC_VERSION\n"
            "def _gsrVcRaw = System.getenv('ANDROID_VERSION_CODE')\n"
            "int gsrVersionCode = 1\n"
            "if (_gsrVcRaw != null) {\n"
            "    try {\n"
            "        int _parsed = Integer.parseInt(_gsrVcRaw.trim())\n"
            "        if (_parsed >= 1) { gsrVersionCode = _parsed }\n"
            "    } catch (Exception ignored) {}\n"
            "}\n"
            "def _gsrVnRaw = System.getenv('ANDROID_VERSION_NAME')\n"
            "String gsrVersionName = (_gsrVnRaw != null && !_gsrVnRaw.trim().isEmpty()) ? _gsrVnRaw.trim() : '1.0.0'\n\n"
        )
        if "android {" in gtxt:
            gtxt = gtxt.replace("android {", version_header + "android {", 1)
        else:
            gtxt = version_header + gtxt
        changed = True

    gtxt_new, _ = re.subn(
        r"(?m)^([ \t]*)versionCode\b[^\n]*$",
        lambda m: m.group(1) + "versionCode = gsrVersionCode",
        gtxt,
        count=1,
    )
    gtxt_new, _ = re.subn(
        r"(?m)^([ \t]*)versionName\b[^\n]*$",
        lambda m: m.group(1) + "versionName = gsrVersionName",
        gtxt_new,
        count=1,
    )
    if gtxt_new != gtxt:
        gtxt = gtxt_new
        changed = True

    if "ANDROID_KEYSTORE_PATH" not in gtxt:
        signing_block = (
            "    signingConfigs {\n"
            "        release {\n"
            "            def ksPath = System.getenv('ANDROID_KEYSTORE_PATH')\n"
            "            if (ksPath != null && !ksPath.trim().isEmpty()) {\n"
            "                storeFile file(ksPath.trim())\n"
            "                storePassword System.getenv('ANDROID_KEYSTORE_PASSWORD')\n"
            "                keyAlias System.getenv('ANDROID_KEY_ALIAS')\n"
            "                keyPassword System.getenv('ANDROID_KEY_PASSWORD')\n"
            "            }\n"
            "        }\n"
            "    }\n"
            "    buildTypes {"
        )
        if "    buildTypes {" in gtxt:
            gtxt = gtxt.replace("    buildTypes {", signing_block, 1)
            changed = True
        else:
            gtxt_new, n = re.subn(
                r"(?m)^[ \t]*buildTypes\s*\{",
                lambda _: signing_block,
                gtxt,
                count=1,
            )
            if n:
                gtxt = gtxt_new
                changed = True

        bt_idx = gtxt.find("buildTypes {")
        assert bt_idx != -1, "buildTypes block not found in build.gradle"
        m_rel = re.search(r"(?m)^([ \t]*release\s*\{)", gtxt[bt_idx:])
        assert m_rel is not None, "release block inside buildTypes not found in build.gradle"
        abs_start = bt_idx + m_rel.start()
        abs_end = bt_idx + m_rel.end()
        insert = (
            m_rel.group(1)
            + "\n            def _ks = System.getenv('ANDROID_KEYSTORE_PATH')"
            + "\n            if (_ks != null && !_ks.trim().isEmpty()) {"
            + "\n                signingConfig signingConfigs.release"
            + "\n            }"
        )
        gtxt = gtxt[:abs_start] + insert + gtxt[abs_end:]
        changed = True

    if changed:
        gradle_path.write_text(gtxt, encoding="utf-8", newline="\n")
        print("Configured release signingConfigs & Groovy-safe gsrVersionCode/gsrVersionName in mobile/android/app/build.gradle.")
    else:
        print("mobile/android/app/build.gradle already configured for release signing.")


if __name__ == "__main__":
    sync_www()
    stamp_android_resources()
    configure_android_signing()
