#!/usr/bin/env python3
"""Generate unified high-DPI brand assets for Global Scouting Radar.

Outputs:
  - desktop/radar.ico (16, 24, 32, 48, 64, 128, 256 px)
  - frontend/icons/icon-192.png
  - frontend/icons/icon-512.png
  - frontend/icons/icon-maskable-512.png
  - frontend/icons/brand-emblem.svg
"""
from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent

BRAND_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128" fill="none">
  <defs>
    <radialGradient id="gsrBg" cx="50%" cy="45%" r="58%">
      <stop offset="0%" stop-color="#1b1530"/>
      <stop offset="100%" stop-color="#0b0b11"/>
    </radialGradient>
    <linearGradient id="gsrRing" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#a78bfa"/>
      <stop offset="55%" stop-color="#7c3aed"/>
      <stop offset="100%" stop-color="#22d3ee"/>
    </linearGradient>
    <linearGradient id="gsrSweep" x1="50%" y1="50%" x2="92%" y2="16%">
      <stop offset="0%" stop-color="#22d3ee" stop-opacity="0.46"/>
      <stop offset="100%" stop-color="#7c3aed" stop-opacity="0.04"/>
    </linearGradient>
  </defs>
  <rect x="4" y="4" width="120" height="120" rx="28" fill="url(#gsrBg)" stroke="url(#gsrRing)" stroke-width="3.5"/>
  <path d="M64 64 L64 16 A48 48 0 0 1 106 40 Z" fill="url(#gsrSweep)"/>
  <circle cx="64" cy="64" r="46" stroke="#7c3aed" stroke-opacity="0.72" stroke-width="2.5"/>
  <circle cx="64" cy="64" r="30" stroke="#a78bfa" stroke-opacity="0.48" stroke-width="2" stroke-dasharray="5 4"/>
  <circle cx="64" cy="64" r="15" stroke="#22d3ee" stroke-opacity="0.55" stroke-width="1.8"/>
  <line x1="64" y1="16" x2="64" y2="112" stroke="#a78bfa" stroke-opacity="0.28" stroke-width="1.8"/>
  <line x1="16" y1="64" x2="112" y2="64" stroke="#a78bfa" stroke-opacity="0.28" stroke-width="1.8"/>
  <line x1="64" y1="64" x2="101" y2="37" stroke="#22d3ee" stroke-width="2.6" stroke-linecap="round"/>
  <circle cx="88" cy="40" r="4.5" fill="#22d3ee"/>
  <circle cx="42" cy="49" r="3.4" fill="#c4b5fd"/>
  <circle cx="79" cy="86" r="3.4" fill="#34d399"/>
  <circle cx="64" cy="64" r="7.5" fill="#7c3aed" stroke="#ffffff" stroke-width="2.4"/>
</svg>
"""


def render_brand_png(
    size: int = 512,
    *,
    status_color: str = "#7C3AED",
    maskable: bool = False,
) -> Image.Image:
    """Render an anti-aliased 2x supersampled Global Scouting Radar emblem."""
    ss = max(256, size * 2)
    img = Image.new("RGBA", (ss, ss), (11, 11, 17, 255) if maskable else (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")

    pad = int(ss * (0.14 if maskable else 0.04))
    radius = int(ss * 0.22)
    cx = ss // 2
    cy = ss // 2
    max_r = (ss // 2) - pad - int(ss * 0.04)

    if not maskable:
        draw.rounded_rectangle(
            (pad, pad, ss - pad, ss - pad),
            radius=radius,
            fill=(15, 13, 27, 255),
            outline=(124, 58, 237, 245),
            width=max(2, int(ss * 0.028)),
        )
    else:
        draw.rectangle((0, 0, ss, ss), fill=(15, 13, 27, 255))

    for step in range(5, 0, -1):
        rr = int(max_r * (step / 5.0))
        alpha = int(14 + (6 - step) * 6)
        draw.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=(124, 58, 237, alpha))

    sweep_box = (cx - max_r, cy - max_r, cx + max_r, cy + max_r)
    draw.pieslice(sweep_box, start=270, end=330, fill=(34, 211, 238, 62))
    draw.pieslice(sweep_box, start=295, end=330, fill=(34, 211, 238, 92))

    draw.ellipse(sweep_box, outline=(139, 92, 246, 220), width=max(2, int(ss * 0.020)))
    r2 = int(max_r * 0.66)
    draw.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), outline=(167, 139, 250, 140), width=max(1, int(ss * 0.014)))
    r3 = int(max_r * 0.34)
    draw.ellipse((cx - r3, cy - r3, cx + r3, cy + r3), outline=(34, 211, 238, 150), width=max(1, int(ss * 0.012)))

    lw = max(1, int(ss * 0.012))
    draw.line((cx, cy - max_r, cx, cy + max_r), fill=(167, 139, 250, 85), width=lw)
    draw.line((cx - max_r, cy, cx + max_r, cy), fill=(167, 139, 250, 85), width=lw)

    ang = math.radians(330)
    nx = cx + int(math.cos(ang) * max_r)
    ny = cy + int(math.sin(ang) * max_r)
    draw.line((cx, cy, nx, ny), fill=(34, 211, 238, 245), width=max(2, int(ss * 0.020)))

    blips = [
        (0.56, -0.52, 0.044, (34, 211, 238, 255)),
        (-0.48, -0.34, 0.034, (196, 181, 253, 245)),
        (0.36, 0.48, 0.034, (52, 211, 153, 245)),
    ]
    for dx, dy, br, col in blips:
        bx = cx + int(max_r * dx)
        by = cy + int(max_r * dy)
        rad = max(2, int(ss * br))
        draw.ellipse((bx - rad, by - rad, bx + rad, by + rad), fill=col)

    hx = str(status_color or "#7C3AED").lstrip("#")
    if len(hx) != 6:
        hx = "7C3AED"
    rgb = tuple(int(hx[i : i + 2], 16) for i in (0, 2, 4))
    cr = max(3, int(ss * 0.068))
    draw.ellipse(
        (cx - cr, cy - cr, cx + cr, cy + cr),
        fill=rgb + (255,),
        outline=(255, 255, 255, 245),
        width=max(2, int(ss * 0.018)),
    )

    return img.resize((size, size), Image.Resampling.LANCZOS)


def generate_all(repo_root: Path | None = None) -> dict[str, str]:
    root = (repo_root or ROOT).resolve()
    icons_dir = root / "frontend" / "icons"
    desktop_dir = root / "desktop"
    icons_dir.mkdir(parents=True, exist_ok=True)
    desktop_dir.mkdir(parents=True, exist_ok=True)

    img512 = render_brand_png(512, maskable=False)
    img192 = render_brand_png(192, maskable=False)
    img_mask = render_brand_png(512, maskable=True)

    p512 = icons_dir / "icon-512.png"
    p192 = icons_dir / "icon-192.png"
    pmask = icons_dir / "icon-maskable-512.png"
    psvg = icons_dir / "brand-emblem.svg"
    pico = desktop_dir / "radar.ico"

    img512.save(p512, format="PNG")
    img192.save(p192, format="PNG")
    img_mask.save(pmask, format="PNG")
    psvg.write_text(BRAND_SVG, encoding="utf-8", newline="\n")
    img512.save(
        pico,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    return {
        "ico": str(pico),
        "icon_512": str(p512),
        "icon_192": str(p192),
        "icon_maskable": str(pmask),
        "brand_svg": str(psvg),
    }


if __name__ == "__main__":
    out = generate_all()
    for k, v in out.items():
        print(f"[BRAND] {k:14s} -> {v} ({Path(v).stat().st_size:,} B)")
