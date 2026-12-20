#!/usr/bin/env python3
"""
Generates crisp multi-size PWA icons for Global Scouting Radar:
  - frontend/icons/icon-192.png
  - frontend/icons/icon-512.png
  - frontend/icons/icon-maskable-512.png
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ICONS_DIR = ROOT / "frontend" / "icons"


def draw_radar_icon(size: int, maskable: bool = False) -> Image.Image:
    ss = size * 2
    bg = (13, 13, 22, 255) if maskable else (0, 0, 0, 0)
    im = Image.new("RGBA", (ss, ss), bg)
    draw = ImageDraw.Draw(im, "RGBA")

    pad = int(ss * (0.14 if maskable else 0.04))
    d = ss - 2 * pad
    cx = ss / 2.0
    cy = ss / 2.0
    r = d / 2.0
    box = (pad, pad, pad + d, pad + d)

    draw.ellipse(box, fill=(13, 13, 22, 255))
    draw.pieslice(box, start=-65, end=-5, fill=(16, 185, 129, 92))

    cw = max(2, int(ss * 0.012))
    inset = int(ss * 0.05)
    draw.line((cx, pad + inset, cx, ss - pad - inset), fill=(148, 163, 184, 72), width=cw)
    draw.line((pad + inset, cy, ss - pad - inset, cy), fill=(148, 163, 184, 72), width=cw)

    rw = max(2, int(ss * 0.018))
    ow = max(4, int(ss * 0.034))
    for frac, color in ((0.35, (34, 211, 238, 160)), (0.68, (124, 58, 237, 185))):
        rf = r * frac
        draw.ellipse((cx - rf, cy - rf, cx + rf, cy + rf), outline=color, width=rw)
    draw.ellipse(box, outline=(124, 58, 237, 255), width=ow)

    nw = max(3, int(ss * 0.022))
    ang = math.radians(-65.0)
    nx = cx + (r * 0.92) * math.cos(ang)
    ny = cy + (r * 0.92) * math.sin(ang)
    draw.line((cx, cy, nx, ny), fill=(52, 211, 153, 245), width=nw)

    blips = [
        (cx + r * 0.42, cy - r * 0.40, r * 0.12, (52, 211, 153, 255)),
        (cx - r * 0.44, cy + r * 0.24, r * 0.10, (251, 191, 36, 255)),
        (cx, cy, r * 0.085, (34, 211, 238, 255)),
    ]
    for bx, by, br, col in blips:
        draw.ellipse((bx - br, by - br, bx + br, by + br), fill=col)

    return im.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    for fname, sz, maskable in [
        ("icon-192.png", 192, False),
        ("icon-512.png", 512, False),
        ("icon-maskable-512.png", 512, True),
    ]:
        out = ICONS_DIR / fname
        draw_radar_icon(sz, maskable=maskable).save(out, format="PNG", optimize=True)
        print(f"Generated {out.relative_to(ROOT).as_posix()} ({sz}x{sz}, {out.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
