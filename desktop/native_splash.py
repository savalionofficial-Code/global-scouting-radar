"""Native Windows per-pixel-alpha floating splash + frameless resize/DWM helpers.

Uses explicit 64-bit Win32 ctypes prototypes (argtypes/restype) for every
user32/gdi32/kernel32/dwmapi call so 64-bit Windows ASLR handles never truncate.

3-Act Splash Choreography (~3.35s, zero card box, zero borders, zero progress bar):
  Act 1 (0.00s - 0.90s): 18 map-key colored job nodes sequentially pop into view.
  Act 2 (0.90s - 1.32s): Central glowing dot opens vertically like an eye (iris + pupil)
                         as subtle radar guide rings materialize.
  Act 3 (1.22s - 3.35s): 3 expanding sonar pulses radiate outward across the nodes,
                         illuminating each ping with a color-matched discovery glow,
                         before the eye gently closes & dissolves into the app.
"""
from __future__ import annotations

import math
import os
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Callable

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]

NODE_KEY_RGB: tuple[tuple[int, int, int], ...] = (
    (34, 211, 238),   # Paid ($)       #22d3ee
    (52, 211, 153),   # Volunteer      #34d399
    (232, 121, 249),  # Internship     #e879f9
    (251, 191, 36),   # Ongoing Path   #fbbf24
    (129, 140, 248),  # Target         #818cf8
    (167, 139, 250),  # CV Match       #a78bfa
)

_NODE_SEEDS: tuple[tuple[float, float, float, int], ...] = (
    (0.26, 0.35, 3.6, 0),
    (0.32, 1.55, 3.4, 1),
    (0.29, 2.72, 3.6, 2),
    (0.35, 3.92, 3.3, 3),
    (0.31, 5.15, 3.6, 4),
    (0.50, 0.78, 4.1, 5),
    (0.55, 1.92, 3.8, 0),
    (0.52, 3.12, 4.0, 1),
    (0.58, 4.35, 3.7, 2),
    (0.53, 5.58, 3.9, 3),
    (0.73, 0.18, 4.2, 4),
    (0.77, 1.15, 3.9, 0),
    (0.72, 2.28, 4.0, 5),
    (0.78, 3.48, 3.8, 1),
    (0.75, 4.72, 4.1, 2),
    (0.80, 5.88, 3.8, 3),
    (0.64, 2.65, 3.6, 0),
    (0.66, 0.95, 3.5, 4),
)

LIGHT_SKINS = {
    "plain_light",
    "gloss_pearl",
    "swirl_botanical",
    "tactical_parchment",
    "tactical_chalk",
}

_SPLASH_RUN_LOCK = threading.Lock()
_WIN32_PROTOTYPES_READY = False


def _log_splash_error(context: str, exc: BaseException) -> None:
    try:
        base = Path(os.environ.get("APPDATA") or (Path.home() / ".local" / "share"))
        log_dir = base / "GlobalScoutingRadar"
        log_dir.mkdir(parents=True, exist_ok=True)
        with (log_dir / "splash_debug.log").open("a", encoding="utf-8") as fh:
            fh.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {context}: {exc!r}\n")
            fh.write(traceback.format_exc() + "\n")
    except Exception:
        pass


def compute_pulse_state(
    elapsed_s: float,
    total_s: float = 3.35,
    pulse_count: int = 3,
    node_intro_s: float = 0.90,
) -> dict[str, Any]:
    """Compute normalized 3-act choreography: sequential nodes -> eye open -> 3 pulses."""
    t = max(0.0, float(elapsed_s))
    dur = max(1.6, float(total_s))
    intro = min(dur * 0.36, max(0.2, float(node_intro_s)))
    n = max(1, int(pulse_count))

    node_reveal_frac = min(1.0, t / intro)

    eye_start = max(0.0, intro - 0.04)
    if t < eye_start:
        eye_open = 0.0
    elif t < eye_start + 0.42:
        p = (t - eye_start) / 0.42
        eye_open = 1.0 - (1.0 - p) ** 2.6
    elif t > dur - 0.42:
        p = max(0.0, (dur - t) / 0.42)
        eye_open = p ** 1.6
    else:
        eye_open = 1.0

    radar_alpha = min(1.0, max(0.0, (t - eye_start) / 0.38))

    pulse_start = intro + 0.08
    pulse_span = max(0.6, dur - pulse_start)
    if t < pulse_start:
        pulse_active = False
        pulse_idx = -1
        pulse_phase = 0.0
    else:
        pulse_active = True
        pt = t - pulse_start
        cycle_s = pulse_span / float(n)
        pulse_idx = min(n - 1, int(pt // cycle_s))
        pulse_phase = min(1.0, (pt - pulse_idx * cycle_s) / cycle_s)

    overall = min(1.0, t / dur)
    fade_in = min(1.0, t / 0.14)
    fade_out = 1.0 if t < (dur - 0.36) else max(0.0, (dur - t) / 0.36)

    converge = 0.0
    if pulse_active and pulse_idx == n - 1 and pulse_phase > 0.50:
        converge = min(1.0, (pulse_phase - 0.50) / 0.50)

    return {
        "node_reveal_frac": node_reveal_frac,
        "eye_open": float(eye_open),
        "radar_alpha": float(radar_alpha),
        "pulse_active": pulse_active,
        "pulse_index": pulse_idx,
        "pulse_phase": float(pulse_phase),
        "overall": overall,
        "master_alpha": float(fade_in * fade_out),
        "converge": float(converge),
        "finished": t >= dur,
    }


class ThreePulseFrameRenderer:
    """Vectorized NumPy renderer for 32-bit premultiplied BGRA floating frames."""

    def __init__(self, size: int = 440, is_light: bool = False, style: str = "radar_discovery") -> None:
        if np is None:
            raise RuntimeError("numpy is required for ThreePulseFrameRenderer")
        self.size = int(size)
        self.is_light = bool(is_light)
        self.style = str(style or "radar_discovery").strip().lower()
        self.cx = self.size * 0.5
        self.cy = self.size * 0.5
        self.max_r = self.size * 0.44

        yy, xx = np.mgrid[0:self.size, 0:self.size].astype(np.float32)
        self._xx = xx
        self._yy = yy
        dx = xx - self.cx
        dy = yy - self.cy
        self._dx = dx
        self._dy = dy
        self._dist = np.hypot(dx, dy)
        self._angle = (np.arctan2(dy, dx) + 2.0 * math.pi) % (2.0 * math.pi)

        core_norm = np.clip(self._dist / (self.max_r * 1.06), 0.0, 1.0)
        if self.is_light:
            self._halo_rgb = np.array([244.0, 246.0, 252.0], dtype=np.float32)
            self._halo_alpha = np.power(1.0 - core_norm, 2.2) * 0.58
        else:
            self._halo_rgb = np.array([11.0, 10.0, 24.0], dtype=np.float32)
            self._halo_alpha = np.power(1.0 - core_norm, 2.1) * 0.68

        ring_mask = np.zeros((self.size, self.size), dtype=np.float32)
        for frac in (0.30, 0.58, 0.84):
            rr = self.max_r * frac
            ring_mask = np.maximum(ring_mask, np.exp(-0.5 * ((self._dist - rr) / 1.15) ** 2))
        self._guide_rings = ring_mask * (0.20 if self.is_light else 0.24)
        self._guide_rgb = np.array([109.0, 40.0, 217.0] if self.is_light else [167.0, 139.0, 250.0], dtype=np.float32)

        self._node_discovered = [False] * len(_NODE_SEEDS)
        self._node_glow = [0.0] * len(_NODE_SEEDS)

    def render_bgra_premultiplied(self, elapsed_s: float, total_s: float = 3.35) -> bytes:
        st = compute_pulse_state(elapsed_s, total_s=total_s, pulse_count=3, node_intro_s=0.90)
        master = float(st["master_alpha"])
        radar_alpha = float(st["radar_alpha"])
        eye_open = float(st["eye_open"])
        pulse_active = bool(st["pulse_active"])
        pulse_idx = int(st["pulse_index"])
        phase = float(st["pulse_phase"])
        converge = float(st["converge"])

        s = self.size
        halo_scale = 0.28 + 0.72 * radar_alpha
        a_ch = self._halo_alpha * halo_scale
        r_ch = self._halo_rgb[0] * a_ch
        g_ch = self._halo_rgb[1] * a_ch
        b_ch = self._halo_rgb[2] * a_ch

        pulse_r = -100.0
        pulse_fade = 0.0
        if radar_alpha > 0.01:
            gr = self._guide_rings * radar_alpha
            r_ch += self._guide_rgb[0] * gr
            g_ch += self._guide_rgb[1] * gr
            b_ch += self._guide_rgb[2] * gr
            a_ch = np.maximum(a_ch, gr)

            if pulse_active:
                eased = 1.0 - (1.0 - phase) ** 2.1
                pulse_r = eased * self.max_r * 1.03
                pulse_fade = math.sin(phase * math.pi) * (0.88 if pulse_idx < 2 else 1.0)
                if pulse_r > 3.0 and pulse_fade > 0.01:
                    band = np.exp(-0.5 * ((self._dist - pulse_r) / 3.4) ** 2) * pulse_fade
                    trail = (
                        np.where(self._dist < pulse_r, np.exp(-(pulse_r - self._dist) / 26.0), 0.0)
                        * pulse_fade
                        * 0.28
                    )
                    r_ch += (124.0 * trail + 34.0 * band)
                    g_ch += (58.0 * trail + 211.0 * band)
                    b_ch += (237.0 * trail + 238.0 * band)
                    a_ch = np.maximum(a_ch, np.clip(band * 0.94 + trail * 0.56, 0.0, 1.0))

            sweep_ang = (max(0.0, elapsed_s - 0.86) * 2.55) % (2.0 * math.pi)
            ang_diff = (sweep_ang - self._angle + 2.0 * math.pi) % (2.0 * math.pi)
            in_rad = (self._dist <= self.max_r * 0.94).astype(np.float32) * radar_alpha
            sector = np.power(np.clip(1.0 - ang_diff / 0.72, 0.0, 1.0), 2.2) * in_rad * 0.22
            needle = np.exp(-0.5 * (np.minimum(ang_diff, 2.0 * math.pi - ang_diff) / 0.022) ** 2) * in_rad * 0.52
            r_ch += 124.0 * sector + 34.0 * needle
            g_ch += 58.0 * sector + 211.0 * needle
            b_ch += 237.0 * sector + 238.0 * needle
            a_ch = np.maximum(a_ch, np.clip(sector + needle * 0.82, 0.0, 1.0))

        if self.style != "classic_sweep":
            n_total = len(_NODE_SEEDS)
            for idx, (rf, ang0, base_r, c_idx) in enumerate(_NODE_SEEDS):
                appear_t = (idx / float(max(1, n_total))) * 0.78
                if elapsed_s < appear_t:
                    continue
                age = elapsed_s - appear_t
                pop_in = min(1.0, age / 0.16)
                intro_spark = max(0.0, 1.0 - age / 0.26) * 0.55

                eff_rf = rf * (1.0 - converge * 0.62)
                ang = ang0 + math.sin(elapsed_s * 0.9 + idx * 0.7) * 0.05 + converge * 0.35
                nx = self.cx + math.cos(ang) * (eff_rf * self.max_r)
                ny = self.cy + math.sin(ang) * (eff_rf * self.max_r)
                ndist = math.hypot(nx - self.cx, ny - self.cy)

                if pulse_active and abs(ndist - pulse_r) < 13.5 and pulse_fade > 0.10:
                    self._node_discovered[idx] = True
                    self._node_glow[idx] = 1.0
                else:
                    floor_g = 0.36 if self._node_discovered[idx] else 0.0
                    self._node_glow[idx] = max(floor_g, self._node_glow[idx] * 0.91)

                g = max(self._node_glow[idx], intro_spark)
                nr, ng, nb = NODE_KEY_RGB[c_idx % len(NODE_KEY_RGB)]

                pad = int(26 + g * 18)
                x0 = max(0, int(nx) - pad)
                x1 = min(s, int(nx) + pad + 1)
                y0 = max(0, int(ny) - pad)
                y1 = min(s, int(ny) + pad + 1)
                if x1 <= x0 or y1 <= y0:
                    continue

                lx = self._xx[y0:y1, x0:x1] - nx
                ly = self._yy[y0:y1, x0:x1] - ny
                ld = np.hypot(lx, ly)

                halo_sigma = 5.2 + g * 9.5
                halo = np.exp(-0.5 * (ld / halo_sigma) ** 2) * (0.18 + 0.72 * g) * pop_in

                ripple = 0.0
                if self._node_glow[idx] > 0.40:
                    rip_r = base_r + (1.0 - self._node_glow[idx]) * 20.0 + 4.0
                    ripple = np.exp(-0.5 * ((ld - rip_r) / 1.35) ** 2) * ((self._node_glow[idx] - 0.35) * 1.15)

                core_r = (base_r * (0.5 + 0.5 * pop_in)) + g * 1.35
                core = np.clip((core_r + 1.0 - ld), 0.0, 1.0) * (0.72 if not self._node_discovered[idx] else 0.99) * pop_in
                spark = np.clip((core_r * 0.58 - ld), 0.0, 1.0) * max(0.0, (g - 0.42) * 1.8) * pop_in

                add_w = np.clip(halo + ripple + core, 0.0, 1.2)
                r_ch[y0:y1, x0:x1] += nr * add_w + 255.0 * spark
                g_ch[y0:y1, x0:x1] += ng * add_w + 255.0 * spark
                b_ch[y0:y1, x0:x1] += nb * add_w + 255.0 * spark
                a_ch[y0:y1, x0:x1] = np.maximum(
                    a_ch[y0:y1, x0:x1],
                    np.clip(halo * 0.85 + ripple + core + spark, 0.0, 1.0),
                )

        if eye_open > 0.01:
            ex0, ex1 = max(0, int(self.cx) - 48), min(s, int(self.cx) + 49)
            ey0, ey1 = max(0, int(self.cy) - 48), min(s, int(self.cy) + 49)
            edx = self._dx[ey0:ey1, ex0:ex1]
            edy = self._dy[ey0:ey1, ex0:ex1]
            ed = np.hypot(edx, edy)

            rx = 26.0 * (0.45 + 0.55 * eye_open)
            ry = 14.5 * eye_open
            nx_e = np.clip(np.abs(edx) / max(1.0, rx), 0.0, 1.0)
            lid_y = ry * (1.0 - nx_e * nx_e)
            in_x = np.clip((rx + 1.2 - np.abs(edx)) / 1.8, 0.0, 1.0)
            inside_eye = np.clip((lid_y + 1.1 - np.abs(edy)) / 1.8, 0.0, 1.0) * in_x
            lid_rim = np.exp(-0.5 * ((np.abs(edy) - lid_y) / 1.25) ** 2) * in_x * (0.75 + 0.25 * eye_open)

            iris_r = 9.5 * (0.55 + 0.45 * eye_open)
            iris_ring = np.exp(-0.5 * ((ed - iris_r * 0.72) / 2.2) ** 2) * inside_eye
            iris_fill = np.clip((iris_r + 1.0 - ed) / 1.5, 0.0, 1.0) * inside_eye
            pupil = np.clip((iris_r * 0.40 + 0.6 - ed) / 1.2, 0.0, 1.0) * inside_eye
            glint = np.exp(-0.5 * (np.hypot(edx - 2.6, edy + 2.4) / 1.55) ** 2) * inside_eye * eye_open
            eye_aura = np.exp(-0.5 * (ed / (15.0 + 7.0 * eye_open)) ** 2) * (0.45 + 0.35 * pulse_fade) * eye_open

            r_eye = 124.0 * (eye_aura + iris_fill * 0.85) + 34.0 * (iris_ring * 0.9 + lid_rim * 0.65) + 255.0 * (glint + lid_rim * 0.45) - 95.0 * pupil
            g_eye = 58.0 * (eye_aura + iris_fill * 0.65) + 211.0 * (iris_ring * 0.9 + lid_rim * 0.65) + 255.0 * (glint + lid_rim * 0.45) - 45.0 * pupil
            b_eye = 237.0 * (eye_aura + iris_fill * 0.95) + 238.0 * (iris_ring * 0.9 + lid_rim * 0.65) + 255.0 * (glint + lid_rim * 0.45) - 160.0 * pupil
            a_eye = np.clip(eye_aura * 0.82 + inside_eye * 0.88 + lid_rim * 0.95 + glint, 0.0, 1.0)

            r_ch[ey0:ey1, ex0:ex1] = np.clip(r_ch[ey0:ey1, ex0:ex1] + np.maximum(0.0, r_eye), 0.0, 255.0)
            g_ch[ey0:ey1, ex0:ex1] = np.clip(g_ch[ey0:ey1, ex0:ex1] + np.maximum(0.0, g_eye), 0.0, 255.0)
            b_ch[ey0:ey1, ex0:ex1] = np.clip(b_ch[ey0:ey1, ex0:ex1] + np.maximum(0.0, b_eye), 0.0, 255.0)
            a_ch[ey0:ey1, ex0:ex1] = np.maximum(a_ch[ey0:ey1, ex0:ex1], a_eye)

        a_final = np.clip(a_ch * master, 0.0, 1.0)
        r_pre = np.clip(r_ch * master, 0.0, 255.0)
        g_pre = np.clip(g_ch * master, 0.0, 255.0)
        b_pre = np.clip(b_ch * master, 0.0, 255.0)
        max_c = a_final * 255.0
        r_pre = np.minimum(r_pre, max_c)
        g_pre = np.minimum(g_pre, max_c)
        b_pre = np.minimum(b_pre, max_c)

        bgra = np.empty((s, s, 4), dtype=np.uint8)
        bgra[:, :, 0] = b_pre.astype(np.uint8)
        bgra[:, :, 1] = g_pre.astype(np.uint8)
        bgra[:, :, 2] = r_pre.astype(np.uint8)
        bgra[:, :, 3] = max_c.astype(np.uint8)
        return bgra.tobytes()


# =============================================================================
# Explicit 64-bit Win32 Prototypes (Prevents ASLR Handle Truncation)
# =============================================================================

def _configure_win32_apis():
    """Bind strict 64-bit argtypes & restype on user32, gdi32, kernel32 & dwmapi."""
    global _WIN32_PROTOTYPES_READY
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    LRESULT = ctypes.c_ssize_t
    HANDLE = ctypes.c_void_p

    if not _WIN32_PROTOTYPES_READY:
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = HANDLE

        user32.DefWindowProcW.argtypes = [HANDLE, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.DefWindowProcW.restype = LRESULT

        user32.RegisterClassExW.argtypes = [ctypes.c_void_p]
        user32.RegisterClassExW.restype = wintypes.ATOM

        user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, HANDLE]
        user32.UnregisterClassW.restype = wintypes.BOOL

        user32.CreateWindowExW.argtypes = [
            wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            HANDLE, HANDLE, HANDLE, ctypes.c_void_p,
        ]
        user32.CreateWindowExW.restype = HANDLE

        user32.DestroyWindow.argtypes = [HANDLE]
        user32.DestroyWindow.restype = wintypes.BOOL

        user32.ShowWindow.argtypes = [HANDLE, ctypes.c_int]
        user32.ShowWindow.restype = wintypes.BOOL

        user32.SetWindowPos.argtypes = [
            HANDLE, HANDLE, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT
        ]
        user32.SetWindowPos.restype = wintypes.BOOL

        user32.GetDC.argtypes = [HANDLE]
        user32.GetDC.restype = HANDLE

        user32.ReleaseDC.argtypes = [HANDLE, HANDLE]
        user32.ReleaseDC.restype = ctypes.c_int

        user32.UpdateLayeredWindow.argtypes = [
            HANDLE, HANDLE, ctypes.c_void_p, ctypes.c_void_p,
            HANDLE, ctypes.c_void_p, wintypes.COLORREF, ctypes.c_void_p, wintypes.DWORD,
        ]
        user32.UpdateLayeredWindow.restype = wintypes.BOOL

        user32.PeekMessageW.argtypes = [ctypes.c_void_p, HANDLE, wintypes.UINT, wintypes.UINT, wintypes.UINT]
        user32.PeekMessageW.restype = wintypes.BOOL

        user32.TranslateMessage.argtypes = [ctypes.c_void_p]
        user32.TranslateMessage.restype = wintypes.BOOL

        user32.DispatchMessageW.argtypes = [ctypes.c_void_p]
        user32.DispatchMessageW.restype = LRESULT

        user32.GetWindowLongW.argtypes = [HANDLE, ctypes.c_int]
        user32.GetWindowLongW.restype = wintypes.LONG

        user32.SetWindowLongW.argtypes = [HANDLE, ctypes.c_int, wintypes.LONG]
        user32.SetWindowLongW.restype = wintypes.LONG

        user32.SetLayeredWindowAttributes.argtypes = [HANDLE, wintypes.COLORREF, wintypes.BYTE, wintypes.DWORD]
        user32.SetLayeredWindowAttributes.restype = wintypes.BOOL

        user32.GetWindowRect.argtypes = [HANDLE, ctypes.c_void_p]
        user32.GetWindowRect.restype = wintypes.BOOL

        user32.GetWindowPlacement.argtypes = [HANDLE, ctypes.c_void_p]
        user32.GetWindowPlacement.restype = wintypes.BOOL

        user32.IsZoomed.argtypes = [HANDLE]
        user32.IsZoomed.restype = wintypes.BOOL

        user32.GetCursorPos.argtypes = [ctypes.c_void_p]
        user32.GetCursorPos.restype = wintypes.BOOL

        user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
        user32.GetAsyncKeyState.restype = ctypes.c_short

        user32.ReleaseCapture.argtypes = []
        user32.ReleaseCapture.restype = wintypes.BOOL

        user32.PostMessageW.argtypes = [HANDLE, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.PostMessageW.restype = wintypes.BOOL

        user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        user32.FindWindowW.restype = HANDLE

        user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        user32.MonitorFromPoint.restype = HANDLE

        user32.GetMonitorInfoW.argtypes = [HANDLE, ctypes.c_void_p]
        user32.GetMonitorInfoW.restype = wintypes.BOOL

        gdi32.CreateCompatibleDC.argtypes = [HANDLE]
        gdi32.CreateCompatibleDC.restype = HANDLE

        gdi32.CreateDIBSection.argtypes = [
            HANDLE, ctypes.c_void_p, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p), HANDLE, wintypes.DWORD
        ]
        gdi32.CreateDIBSection.restype = HANDLE

        gdi32.SelectObject.argtypes = [HANDLE, HANDLE]
        gdi32.SelectObject.restype = HANDLE

        gdi32.DeleteObject.argtypes = [HANDLE]
        gdi32.DeleteObject.restype = wintypes.BOOL

        gdi32.DeleteDC.argtypes = [HANDLE]
        gdi32.DeleteDC.restype = wintypes.BOOL

        _WIN32_PROTOTYPES_READY = True

    return user32, gdi32, kernel32


def find_window_by_title(title: str) -> int:
    if sys.platform != "win32" or not title:
        return 0
    try:
        user32, _, _ = _configure_win32_apis()
        h = user32.FindWindowW(None, str(title))
        return int(h or 0)
    except Exception:
        return 0


def get_primary_monitor_work_rect() -> tuple[int, int, int, int]:
    if sys.platform != "win32":
        return (0, 0, 1920, 1080)
    try:
        import ctypes
        from ctypes import wintypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass

        class MONITORINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD),
            ]

        user32, _, _ = _configure_win32_apis()
        pt = wintypes.POINT(0, 0)
        hmon = user32.MonitorFromPoint(pt, 1)
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        if hmon and user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            r = mi.rcWork
            if (r.right - r.left) > 200 and (r.bottom - r.top) > 200:
                return (int(r.left), int(r.top), int(r.right), int(r.bottom))
        return (0, 0, int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1)))
    except Exception as exc:
        _log_splash_error("get_primary_monitor_work_rect", exc)
        return (0, 0, 1920, 1080)


def apply_dwm_rounded_corners(hwnd: int) -> bool:
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        import ctypes

        dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
        dwmapi.DwmSetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
        dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long
        val = ctypes.c_int(2)
        hr = dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(hwnd)), 33, ctypes.byref(val), ctypes.sizeof(val))
        return hr == 0
    except Exception:
        return False


def fade_in_window_hwnd(hwnd: int, duration_ms: int = 240) -> None:
    if sys.platform != "win32" or not hwnd:
        return
    try:
        import ctypes

        user32, _, _ = _configure_win32_apis()
        GWL_EXSTYLE = -20
        WS_EX_LAYERED = 0x00080000
        LWA_ALPHA = 0x00000002

        h = ctypes.c_void_p(int(hwnd))
        orig_style = user32.GetWindowLongW(h, GWL_EXSTYLE)
        had_layered = bool(orig_style & WS_EX_LAYERED)
        if not had_layered:
            user32.SetWindowLongW(h, GWL_EXSTYLE, orig_style | WS_EX_LAYERED)

        steps = max(6, int(duration_ms // 16))
        sleep_s = (duration_ms / 1000.0) / float(steps)
        for i in range(steps + 1):
            frac = i / float(steps)
            eased = 1.0 - (1.0 - frac) ** 2
            alpha = max(1, min(255, int(round(eased * 255))))
            user32.SetLayeredWindowAttributes(h, 0, alpha, LWA_ALPHA)
            if i < steps:
                time.sleep(sleep_s)

        if not had_layered:
            user32.SetWindowLongW(h, GWL_EXSTYLE, orig_style)
    except Exception:
        pass


def compute_resized_rect(
    orig_rect: tuple[int, int, int, int],
    edge: str,
    dx: int,
    dy: int,
    min_w: int = 960,
    min_h: int = 620,
) -> tuple[int, int, int, int]:
    """Pure-math resize rect solver for all 8 frameless edges/corners."""
    left, top, right, bottom = orig_rect
    e = str(edge or "").strip().lower()

    if "e" in e:
        right = max(left + min_w, right + dx)
    if "w" in e:
        left = min(right - min_w, left + dx)
    if "s" in e:
        bottom = max(top + min_h, bottom + dy)
    if "n" in e:
        top = min(bottom - min_h, top + dy)

    return (int(left), int(top), int(right - left), int(bottom - top))


def start_frameless_resize_loop(
    hwnd: int,
    edge: str,
    min_w: int = 960,
    min_h: int = 620,
    on_done: Callable[[], None] | None = None,
) -> None:
    if sys.platform != "win32" or not hwnd:
        return
    try:
        import ctypes
        from ctypes import wintypes

        user32, _, _ = _configure_win32_apis()
        h = ctypes.c_void_p(int(hwnd))
        rc = wintypes.RECT()
        pt0 = wintypes.POINT()
        if not user32.GetWindowRect(h, ctypes.byref(rc)):
            return
        if not user32.GetCursorPos(ctypes.byref(pt0)):
            return

        orig = (int(rc.left), int(rc.top), int(rc.right), int(rc.bottom))
        sx0, sy0 = int(pt0.x), int(pt0.y)
        pt = wintypes.POINT()
        last_box = (orig[0], orig[1], orig[2] - orig[0], orig[3] - orig[1])

        t_end = time.monotonic() + 8.0
        while time.monotonic() < t_end:
            if not (user32.GetAsyncKeyState(0x01) & 0x8000):
                break
            if user32.GetCursorPos(ctypes.byref(pt)):
                nx, ny, nw, nh = compute_resized_rect(
                    orig, edge, int(pt.x) - sx0, int(pt.y) - sy0, min_w=min_w, min_h=min_h
                )
                box = (nx, ny, nw, nh)
                if box != last_box:
                    user32.SetWindowPos(h, None, nx, ny, nw, nh, 0x0004 | 0x0010)
                    last_box = box
            time.sleep(0.016)
    except Exception:
        pass
    finally:
        if on_done is not None:
            try:
                on_done()
            except Exception:
                pass


def clamp_window_bounds(
    saved: Any,
    work_rect: tuple[int, int, int, int],
    *,
    min_w: int = 960,
    min_h: int = 620,
    default_w: int = 1360,
    default_h: int = 860,
) -> dict[str, Any]:
    """Clamp persisted window bounds safely inside the active monitor work area."""
    wl, wt, wr, wb = (int(work_rect[0]), int(work_rect[1]), int(work_rect[2]), int(work_rect[3]))
    work_w = max(min_w, wr - wl)
    work_h = max(min_h, wb - wt)

    src = saved if isinstance(saved, dict) else {}
    has_saved = (
        isinstance(src.get("width"), (int, float))
        and isinstance(src.get("height"), (int, float))
        and int(src.get("width")) >= 300
        and int(src.get("height")) >= 300
    )
    if not has_saved:
        w = min(default_w, work_w)
        h = min(default_h, work_h)
        x = wl + max(0, (work_w - w) // 2)
        y = wt + max(0, (work_h - h) // 2)
        return {"x": int(x), "y": int(y), "width": int(w), "height": int(h), "maximized": False}

    w = max(min_w, min(work_w, int(src["width"])))
    h = max(min_h, min(work_h, int(src["height"])))
    raw_x = int(src.get("x", wl + (work_w - w) // 2))
    raw_y = int(src.get("y", wt + (work_h - h) // 2))
    x = max(wl, min(wr - w, raw_x))
    y = max(wt, min(wb - h, raw_y))
    return {
        "x": int(x),
        "y": int(y),
        "width": int(w),
        "height": int(h),
        "maximized": bool(src.get("maximized", False)),
    }


def get_window_rect_state(hwnd: int) -> dict[str, Any] | None:
    """Read normal (restored) window bounds and maximized flag via Win32 GetWindowPlacement."""
    if sys.platform != "win32" or not hwnd:
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class WINDOWPLACEMENT(ctypes.Structure):
            _fields_ = [
                ("length", wintypes.UINT),
                ("flags", wintypes.UINT),
                ("showCmd", wintypes.UINT),
                ("ptMinPosition", wintypes.POINT),
                ("ptMaxPosition", wintypes.POINT),
                ("rcNormalPosition", wintypes.RECT),
            ]

        user32, _, _ = _configure_win32_apis()
        h = ctypes.c_void_p(int(hwnd))
        maximized = bool(user32.IsZoomed(h))
        wp = WINDOWPLACEMENT()
        wp.length = ctypes.sizeof(WINDOWPLACEMENT)
        if user32.GetWindowPlacement(h, ctypes.byref(wp)):
            rc = wp.rcNormalPosition
            w = int(rc.right - rc.left)
            h_px = int(rc.bottom - rc.top)
            if w >= 300 and h_px >= 300:
                return {
                    "x": int(rc.left),
                    "y": int(rc.top),
                    "width": w,
                    "height": h_px,
                    "maximized": maximized or (int(wp.showCmd) == 3),
                }
        rc2 = wintypes.RECT()
        if user32.GetWindowRect(h, ctypes.byref(rc2)):
            w = int(rc2.right - rc2.left)
            h_px = int(rc2.bottom - rc2.top)
            if w >= 300 and h_px >= 300:
                return {
                    "x": int(rc2.left),
                    "y": int(rc2.top),
                    "width": w,
                    "height": h_px,
                    "maximized": maximized,
                }
    except Exception:
        pass
    return None


def animate_window_bounds(
    hwnd: int,
    start_box: tuple[int, int, int, int],
    end_box: tuple[int, int, int, int],
    duration_ms: int = 135,
) -> bool:
    """Atomically ease a Win32 HWND between (x, y, w, h) boxes with zero resize/move jump."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        import ctypes

        user32, _, _ = _configure_win32_apis()
        h = ctypes.c_void_p(int(hwnd))
        sx, sy, sw, sh = start_box
        ex, ey, ew, eh = end_box
        steps = max(1, int(duration_ms // 16))
        sleep_s = (max(16, int(duration_ms)) / 1000.0) / float(steps)
        flags = 0x0004 | 0x0010
        for i in range(1, steps + 1):
            t = i / float(steps)
            e = 1.0 - (1.0 - t) ** 3
            nx = int(round(sx + (ex - sx) * e))
            ny = int(round(sy + (ey - sy) * e))
            nw = int(round(sw + (ew - sw) * e))
            nh = int(round(sh + (eh - sh) * e))
            user32.SetWindowPos(h, None, nx, ny, nw, nh, flags)
            if i < steps:
                time.sleep(sleep_s)
        apply_dwm_rounded_corners(hwnd)
        return True
    except Exception:
        return False


def watch_drag_release(on_done: Callable[[], None]) -> None:
    """Wait until LMB releases after a frameless titlebar drag, then invoke on_done()."""
    if sys.platform != "win32":
        return
    try:
        user32, _, _ = _configure_win32_apis()
        time.sleep(0.08)
        t_end = time.monotonic() + 8.0
        while time.monotonic() < t_end:
            if not (user32.GetAsyncKeyState(0x01) & 0x8000):
                break
            time.sleep(0.03)
        time.sleep(0.06)
        on_done()
    except Exception:
        pass


def start_frameless_drag(hwnd: int) -> None:
    if sys.platform != "win32" or not hwnd:
        return
    try:
        import ctypes

        user32, _, _ = _configure_win32_apis()
        user32.ReleaseCapture()
        user32.PostMessageW(ctypes.c_void_p(int(hwnd)), 0x00A1, 2, 0)
    except Exception:
        pass


def run_native_layered_splash(
    *,
    size: int = 440,
    min_ms: int = 3350,
    max_ms: int = 5800,
    is_light: bool = False,
    style: str = "radar_discovery",
    ready_event: threading.Event | None = None,
    stop_event: threading.Event | None = None,
    on_finished: Callable[[], None] | None = None,
) -> bool:
    if sys.platform != "win32" or np is None:
        if on_finished:
            on_finished()
        return False

    if not _SPLASH_RUN_LOCK.acquire(blocking=False):
        return False

    hwnd = None
    hbitmap = None
    old_bmp = None
    hdc_mem = None
    hdc_screen = None
    cls_name = None
    hinst = None

    try:
        import ctypes
        from ctypes import wintypes

        user32, gdi32, kernel32 = _configure_win32_apis()

        WNDPROC = ctypes.WINFUNCTYPE(
            ctypes.c_ssize_t, ctypes.c_void_p, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
        )

        class WNDCLASSEXW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.UINT),
                ("style", wintypes.UINT),
                ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", ctypes.c_void_p),
                ("hIcon", ctypes.c_void_p),
                ("hCursor", ctypes.c_void_p),
                ("hbrBackground", ctypes.c_void_p),
                ("lpszMenuName", wintypes.LPCWSTR),
                ("lpszClassName", wintypes.LPCWSTR),
                ("hIconSm", ctypes.c_void_p),
            ]

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        class BITMAPINFO(ctypes.Structure):
            _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]

        class BLENDFUNCTION(ctypes.Structure):
            _fields_ = [
                ("BlendOp", ctypes.c_byte),
                ("BlendFlags", ctypes.c_byte),
                ("SourceConstantAlpha", ctypes.c_byte),
                ("AlphaFormat", ctypes.c_byte),
            ]

        @WNDPROC
        def _wnd_proc(h, msg, wparam, lparam):
            return user32.DefWindowProcW(h, msg, wparam, lparam)

        hinst = kernel32.GetModuleHandleW(None)
        cls_name = f"GSRNativeSplash_{os.getpid()}_{int(time.monotonic() * 1000000)}"
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = _wnd_proc
        wc.hInstance = hinst
        wc.lpszClassName = cls_name
        atom = user32.RegisterClassExW(ctypes.byref(wc))
        if not atom:
            raise OSError(f"RegisterClassExW failed (err={ctypes.get_last_error()})")

        left, top, right, bottom = get_primary_monitor_work_rect()
        sx = left + max(0, (right - left - size) // 2)
        sy = top + max(0, (bottom - top - size) // 2)

        ex_style = 0x00080000 | 0x00000008 | 0x00000080 | 0x08000000 | 0x00000020
        hwnd = user32.CreateWindowExW(
            ex_style,
            cls_name,
            "Global Scouting Radar Splash",
            0x80000000,
            sx,
            sy,
            size,
            size,
            None,
            None,
            hinst,
            None,
        )
        if not hwnd:
            raise OSError(f"CreateWindowExW failed (err={ctypes.get_last_error()})")

        hdc_screen = user32.GetDC(None)
        hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = size
        bmi.bmiHeader.biHeight = -size
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0

        bits_ptr = ctypes.c_void_p()
        hbitmap = gdi32.CreateDIBSection(hdc_mem, ctypes.byref(bmi), 0, ctypes.byref(bits_ptr), None, 0)
        if not hbitmap or not bits_ptr.value:
            raise OSError("CreateDIBSection failed")
        old_bmp = gdi32.SelectObject(hdc_mem, hbitmap)

        pt_dst = wintypes.POINT(sx, sy)
        pt_src = wintypes.POINT(0, 0)
        wnd_sz = wintypes.SIZE(size, size)
        blend = BLENDFUNCTION(0, 0, 255, 1)
        HWND_TOPMOST = ctypes.c_void_p(-1)
        SWP_NOACTIVATE = 0x0010
        SWP_SHOWWINDOW = 0x0040

        renderer = ThreePulseFrameRenderer(size=size, is_light=is_light, style=style)

        total_s = max(1.8, float(min_ms) / 1000.0)
        max_s = max(total_s + 0.5, float(max_ms) / 1000.0)
        t_start = time.monotonic()
        msg = wintypes.MSG()
        frame_dt = 1.0 / 45.0
        topmost_asserted = False

        while True:
            if stop_event is not None and stop_event.is_set():
                break
            while user32.PeekMessageW(ctypes.byref(msg), hwnd, 0, 0, 0x0001):
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))

            elapsed = time.monotonic() - t_start
            is_ready = (ready_event is None) or ready_event.is_set()
            render_total = total_s if is_ready else max(total_s, elapsed + 0.40)

            frame_bytes = renderer.render_bgra_premultiplied(elapsed, total_s=render_total)
            ctypes.memmove(bits_ptr.value, frame_bytes, len(frame_bytes))
            user32.UpdateLayeredWindow(
                hwnd,
                hdc_screen,
                ctypes.byref(pt_dst),
                ctypes.byref(wnd_sz),
                hdc_mem,
                ctypes.byref(pt_src),
                0,
                ctypes.byref(blend),
                0x00000002,
            )

            if not topmost_asserted:
                user32.SetWindowPos(hwnd, HWND_TOPMOST, sx, sy, size, size, SWP_SHOWWINDOW | SWP_NOACTIVATE)
                topmost_asserted = True

            if (is_ready and elapsed >= total_s) or elapsed >= max_s:
                break
            time.sleep(frame_dt)

        return True
    except Exception as exc:
        _log_splash_error("run_native_layered_splash", exc)
        return False
    finally:
        try:
            user32, gdi32, _ = _configure_win32_apis()
            if hdc_mem and old_bmp:
                gdi32.SelectObject(hdc_mem, old_bmp)
            if hbitmap:
                gdi32.DeleteObject(hbitmap)
            if hdc_mem:
                gdi32.DeleteDC(hdc_mem)
            if hdc_screen:
                user32.ReleaseDC(None, hdc_screen)
            if hwnd:
                user32.DestroyWindow(hwnd)
            if cls_name and hinst:
                user32.UnregisterClassW(cls_name, hinst)
        except Exception:
            pass
        _SPLASH_RUN_LOCK.release()
        if on_finished:
            on_finished()
