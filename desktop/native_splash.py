"""Native Windows per-pixel-alpha floating 3-pulse discovery splash.

Renders directly onto the desktop via Win32 UpdateLayeredWindow (32-bit
premultiplied BGRA DIB section) so there is zero rectangular box, zero border,
zero progress bar, and zero WebView2 cold-boot gray flash.

Safe to import on non-Windows platforms (Linux CI) without numpy installed.
"""
from __future__ import annotations

import math
import sys
import threading
import time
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
    (0.24, 0.35, 3.6, 0),
    (0.30, 1.55, 3.3, 1),
    (0.27, 2.72, 3.5, 2),
    (0.33, 3.92, 3.2, 3),
    (0.29, 5.15, 3.5, 4),
    (0.49, 0.78, 4.1, 5),
    (0.54, 1.92, 3.7, 0),
    (0.51, 3.12, 4.0, 1),
    (0.57, 4.35, 3.6, 2),
    (0.52, 5.58, 3.9, 3),
    (0.73, 0.18, 4.2, 4),
    (0.77, 1.15, 3.8, 0),
    (0.72, 2.28, 4.0, 5),
    (0.78, 3.48, 3.7, 1),
    (0.75, 4.72, 4.1, 2),
    (0.80, 5.88, 3.8, 3),
    (0.64, 2.65, 3.5, 0),
    (0.66, 0.95, 3.4, 4),
)

LIGHT_SKINS = {
    "plain_light",
    "gloss_pearl",
    "swirl_botanical",
    "tactical_parchment",
    "tactical_chalk",
}


def compute_pulse_state(
    elapsed_s: float,
    total_s: float = 2.85,
    pulse_count: int = 3,
) -> dict[str, Any]:
    """Compute normalized phase for the 3-pulse floating discovery choreography."""
    t = max(0.0, float(elapsed_s))
    dur = max(0.9, float(total_s))
    n = max(1, int(pulse_count))
    cycle_s = dur / float(n)
    pulse_idx = min(n - 1, int(t // cycle_s))
    pulse_phase = min(1.0, (t - pulse_idx * cycle_s) / cycle_s)
    overall = min(1.0, t / dur)
    fade_in = min(1.0, t / 0.22)
    fade_out = 1.0 if t < (dur - 0.34) else max(0.0, (dur - t) / 0.34)
    converge = 0.0
    if pulse_idx == n - 1 and pulse_phase > 0.52:
        converge = min(1.0, (pulse_phase - 0.52) / 0.48)
    return {
        "pulse_index": pulse_idx,
        "pulse_phase": pulse_phase,
        "overall": overall,
        "master_alpha": fade_in * fade_out,
        "converge": converge,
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
        self._dist = np.hypot(dx, dy)
        self._angle = (np.arctan2(dy, dx) + 2.0 * math.pi) % (2.0 * math.pi)

        core_norm = np.clip(self._dist / (self.max_r * 1.06), 0.0, 1.0)
        if self.is_light:
            self._halo_rgb = np.array([244.0, 246.0, 252.0], dtype=np.float32)
            self._halo_alpha = np.power(1.0 - core_norm, 2.2) * 0.62
        else:
            self._halo_rgb = np.array([12.0, 10.0, 24.0], dtype=np.float32)
            self._halo_alpha = np.power(1.0 - core_norm, 2.1) * 0.72

        ring_mask = np.zeros((self.size, self.size), dtype=np.float32)
        for frac in (0.30, 0.58, 0.84):
            rr = self.max_r * frac
            ring_mask = np.maximum(ring_mask, np.exp(-0.5 * ((self._dist - rr) / 1.15) ** 2))
        self._guide_rings = ring_mask * (0.20 if self.is_light else 0.24)
        self._guide_rgb = np.array([109.0, 40.0, 217.0] if self.is_light else [167.0, 139.0, 250.0], dtype=np.float32)

        self._node_discovered = [False] * len(_NODE_SEEDS)
        self._node_glow = [0.0] * len(_NODE_SEEDS)

    def render_bgra_premultiplied(self, elapsed_s: float, total_s: float = 2.85) -> bytes:
        st = compute_pulse_state(elapsed_s, total_s=total_s, pulse_count=3)
        master = float(st["master_alpha"])
        pulse_idx = int(st["pulse_index"])
        phase = float(st["pulse_phase"])
        converge = float(st["converge"])

        s = self.size
        r_ch = self._halo_rgb[0] * self._halo_alpha
        g_ch = self._halo_rgb[1] * self._halo_alpha
        b_ch = self._halo_rgb[2] * self._halo_alpha
        a_ch = self._halo_alpha.copy()

        gr = self._guide_rings
        r_ch += self._guide_rgb[0] * gr
        g_ch += self._guide_rgb[1] * gr
        b_ch += self._guide_rgb[2] * gr
        a_ch = np.maximum(a_ch, gr)

        eased = 1.0 - (1.0 - phase) ** 2.1
        pulse_r = eased * self.max_r * 1.03
        pulse_fade = math.sin(phase * math.pi) * (0.85 if pulse_idx < 2 else 1.0)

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
            a_ch = np.maximum(a_ch, np.clip(band * 0.92 + trail * 0.55, 0.0, 1.0))

        sweep_ang = (elapsed_s * 2.55) % (2.0 * math.pi)
        ang_diff = (sweep_ang - self._angle + 2.0 * math.pi) % (2.0 * math.pi)
        in_rad = (self._dist <= self.max_r * 0.94).astype(np.float32)
        sector = np.power(np.clip(1.0 - ang_diff / 0.72, 0.0, 1.0), 2.2) * in_rad * 0.24
        needle = np.exp(-0.5 * (np.minimum(ang_diff, 2.0 * math.pi - ang_diff) / 0.022) ** 2) * in_rad * 0.55
        r_ch += 124.0 * sector + 34.0 * needle
        g_ch += 58.0 * sector + 211.0 * needle
        b_ch += 237.0 * sector + 238.0 * needle
        a_ch = np.maximum(a_ch, np.clip(sector + needle * 0.85, 0.0, 1.0))

        if self.style != "classic_sweep":
            for idx, (rf, ang0, base_r, c_idx) in enumerate(_NODE_SEEDS):
                eff_rf = rf * (1.0 - converge * 0.62)
                ang = ang0 + math.sin(elapsed_s * 0.9 + idx * 0.7) * 0.05 + converge * 0.35
                nx = self.cx + math.cos(ang) * (eff_rf * self.max_r)
                ny = self.cy + math.sin(ang) * (eff_rf * self.max_r)
                ndist = math.hypot(nx - self.cx, ny - self.cy)

                if abs(ndist - pulse_r) < 13.0 and pulse_fade > 0.12:
                    self._node_discovered[idx] = True
                    self._node_glow[idx] = 1.0
                else:
                    floor_g = 0.34 if self._node_discovered[idx] else 0.0
                    self._node_glow[idx] = max(floor_g, self._node_glow[idx] * 0.91)

                g = self._node_glow[idx]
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

                halo_sigma = 5.5 + g * 9.5
                halo = np.exp(-0.5 * (ld / halo_sigma) ** 2) * (0.16 + 0.72 * g)

                ripple = 0.0
                if g > 0.40:
                    rip_r = base_r + (1.0 - g) * 20.0 + 4.0
                    ripple = np.exp(-0.5 * ((ld - rip_r) / 1.35) ** 2) * ((g - 0.35) * 1.15)

                core_r = base_r + g * 1.35
                core = np.clip((core_r + 1.0 - ld), 0.0, 1.0) * (0.48 if not self._node_discovered[idx] else 0.98)
                spark = np.clip((core_r * 0.58 - ld), 0.0, 1.0) * max(0.0, (g - 0.45) * 1.8)

                add_w = np.clip(halo + ripple + core, 0.0, 1.2)
                r_ch[y0:y1, x0:x1] += nr * add_w + 255.0 * spark
                g_ch[y0:y1, x0:x1] += ng * add_w + 255.0 * spark
                b_ch[y0:y1, x0:x1] += nb * add_w + 255.0 * spark
                a_ch[y0:y1, x0:x1] = np.maximum(
                    a_ch[y0:y1, x0:x1],
                    np.clip(halo * 0.85 + ripple + core + spark, 0.0, 1.0),
                )

        core_glow = np.exp(-0.5 * (self._dist / 14.0) ** 2) * (0.55 + 0.35 * pulse_fade)
        core_dot = np.clip(7.5 - self._dist, 0.0, 1.0)
        core_rim = np.exp(-0.5 * ((self._dist - 8.0) / 1.15) ** 2) * 0.92
        r_ch += 124.0 * (core_glow + core_dot) + 255.0 * core_rim
        g_ch += 58.0 * (core_glow + core_dot) + 255.0 * core_rim
        b_ch += 237.0 * (core_glow + core_dot) + 255.0 * core_rim
        a_ch = np.maximum(a_ch, np.clip(core_glow * 0.85 + core_dot + core_rim, 0.0, 1.0))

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

        user32 = ctypes.windll.user32
        pt = wintypes.POINT(0, 0)
        hmon = user32.MonitorFromPoint(pt, 1)
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        if hmon and user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            r = mi.rcWork
            if (r.right - r.left) > 200 and (r.bottom - r.top) > 200:
                return (int(r.left), int(r.top), int(r.right), int(r.bottom))
        return (0, 0, int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1)))
    except Exception:
        return (0, 0, 1920, 1080)


def apply_dwm_rounded_corners(hwnd: int) -> bool:
    """Apply native Windows 11 DWM rounded corners (DWMWCP_ROUND = 2)."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        import ctypes

        DWMWA_WINDOW_CORNER_PREFERENCE = 33
        DWMWCP_ROUND = 2
        val = ctypes.c_int(DWMWCP_ROUND)
        hr = ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(int(hwnd)),
            ctypes.c_uint(DWMWA_WINDOW_CORNER_PREFERENCE),
            ctypes.byref(val),
            ctypes.sizeof(val),
        )
        return hr == 0
    except Exception:
        return False


def fade_in_window_hwnd(hwnd: int, duration_ms: int = 240) -> None:
    """Smoothly ramp a Win32 HWND from 0% to 100% opacity, then restore normal compositing."""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        import ctypes

        user32 = ctypes.windll.user32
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


def run_native_layered_splash(
    *,
    size: int = 440,
    min_ms: int = 2850,
    max_ms: int = 5200,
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

    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32
        kernel32 = ctypes.windll.kernel32

        WNDPROC = ctypes.WINFUNCTYPE(
            ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
        )

        class WNDCLASSEXW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.UINT),
                ("style", wintypes.UINT),
                ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE),
                ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HANDLE),
                ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR),
                ("lpszClassName", wintypes.LPCWSTR),
                ("hIconSm", wintypes.HICON),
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

        user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.DefWindowProcW.restype = ctypes.c_ssize_t

        @WNDPROC
        def _wnd_proc(hwnd, msg, wparam, lparam):
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        hinst = kernel32.GetModuleHandleW(None)
        cls_name = f"GSRNativeSplash_{int(time.monotonic() * 1000)}_{threading.get_ident()}"
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = _wnd_proc
        wc.hInstance = hinst
        wc.lpszClassName = cls_name
        user32.RegisterClassExW(ctypes.byref(wc))

        left, top, right, bottom = get_primary_monitor_work_rect()
        sx = left + max(0, (right - left - size) // 2)
        sy = top + max(0, (bottom - top - size) // 2)

        WS_POPUP = 0x80000000
        WS_EX_LAYERED = 0x00080000
        WS_EX_TOPMOST = 0x00000008
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_NOACTIVATE = 0x08000000
        WS_EX_TRANSPARENT = 0x00000020

        hwnd = user32.CreateWindowExW(
            WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TRANSPARENT,
            cls_name,
            "Global Scouting Radar Splash",
            WS_POPUP,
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
            if on_finished:
                on_finished()
            return False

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
        gdi32.CreateDIBSection.restype = wintypes.HBITMAP
        hbitmap = gdi32.CreateDIBSection(hdc_mem, ctypes.byref(bmi), 0, ctypes.byref(bits_ptr), None, 0)
        old_bmp = gdi32.SelectObject(hdc_mem, hbitmap)

        pt_dst = wintypes.POINT(sx, sy)
        pt_src = wintypes.POINT(0, 0)
        wnd_sz = wintypes.SIZE(size, size)
        blend = BLENDFUNCTION(0, 0, 255, 1)
        ULW_ALPHA = 0x00000002

        renderer = ThreePulseFrameRenderer(size=size, is_light=is_light, style=style)
        user32.ShowWindow(hwnd, 4)

        total_s = max(1.4, float(min_ms) / 1000.0)
        max_s = max(total_s + 0.5, float(max_ms) / 1000.0)
        t_start = time.monotonic()
        msg = wintypes.MSG()
        frame_dt = 1.0 / 45.0

        try:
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
                    ULW_ALPHA,
                )

                if (is_ready and elapsed >= total_s) or elapsed >= max_s:
                    break
                time.sleep(frame_dt)
        finally:
            gdi32.SelectObject(hdc_mem, old_bmp)
            gdi32.DeleteObject(hbitmap)
            gdi32.DeleteDC(hdc_mem)
            user32.ReleaseDC(None, hdc_screen)
            user32.DestroyWindow(hwnd)
            user32.UnregisterClassW(cls_name, hinst)

        if on_finished:
            on_finished()
        return True
    except Exception:
        if on_finished:
            on_finished()
        return False
