#!/usr/bin/env python3
"""
Global Football Scouting & Analysis Radar — Windows Floating Desktop Widget (v2.0)
==================================================================================
Runs frontend/global-scouting-map.html inside a floating pywebview window with a
pystray Windows system-tray controller that:
  1. Polls opportunities.json AND coverage_summary.json on a background interval.
  2. Color-codes the Windows tray icon dynamically by live mapped scraper health:
       - Emerald (>=90% mapped working)
       - Amber   (80% - 89.9%)
       - Rose    (<80% or feed unreachable)
  3. Shows live telemetry in the tray tooltip & menu ("Health: 95.2% (118/124) • 33 roles").
  4. Lets you jump straight to the Coverage & Health tab from the tray menu.
  5. Sends Windows toast notifications when NEW direct scouting roles appear OR if
     scraper health drops below the configured threshold (default: 85%).
  6. Serves the local project over an ephemeral localhost HTTP server so WebView2
     never hits file:// CORS blocks while syncing live GitHub Pages JSON feeds.

Dependencies:
  pip install pywebview pystray pillow requests
  (optional native Windows toasts: pip install winotify)
"""

from __future__ import annotations

import functools
import http.server
import json
import os
import socketserver
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any

try:
    import requests
except ImportError:
    requests = None  # type: ignore[assignment]

try:
    import webview
except ImportError:
    webview = None  # type: ignore[assignment]

try:
    import pystray
    from PIL import Image, ImageDraw
except ImportError:
    pystray = None  # type: ignore[assignment]
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent

DEFAULT_FEED_URL = (
    "https://savalionofficial-code.github.io/global-scouting-radar/data/opportunities.json"
)
DEFAULT_COVERAGE_URL = (
    "https://savalionofficial-code.github.io/global-scouting-radar/data/coverage_summary.json"
)
DEFAULT_ACTIONS_URL = (
    "https://github.com/savalionofficial-Code/global-scouting-radar/actions"
)

CONFIG_DIR = Path(os.environ.get("APPDATA") or Path.home()) / "GlobalScoutingRadar"
CONFIG_PATH = CONFIG_DIR / "config.json"
STATE_PATH = CONFIG_DIR / "seen_roles.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "feed_url": DEFAULT_FEED_URL,
    "coverage_url": "",  # Auto-derived from feed_url if blank
    "poll_interval_minutes": 30,
    "always_on_top": False,
    "notify_new_roles": True,
    "notify_health_drop": True,
    "min_health_alert_pct": 85.0,
    "window_width": 1240,
    "window_height": 780,
}


def load_config() -> dict[str, Any]:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        try:
            user_cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(user_cfg, dict):
                cfg.update(user_cfg)
        except Exception:
            pass
    else:
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return cfg


def save_config(cfg: dict[str, Any]) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")


def resolve_coverage_url(cfg: dict[str, Any]) -> str:
    explicit = str(cfg.get("coverage_url") or "").strip()
    if explicit:
        return explicit
    feed_url = str(cfg.get("feed_url") or "").strip()
    if feed_url and "opportunities.json" in feed_url:
        return feed_url.replace("opportunities.json", "coverage_summary.json")
    return DEFAULT_COVERAGE_URL


def fetch_json(url: str, timeout: int = 15) -> dict[str, Any] | None:
    sep = "&" if "?" in url else "?"
    target = f"{url}{sep}_t={int(time.time())}"
    try:
        if requests is not None:
            r = requests.get(target, timeout=timeout, headers={"User-Agent": "GlobalScoutingRadarDesktop/2.0"})
            if r.ok:
                return r.json()
            return None
        req = urllib.request.Request(target, headers={"User-Agent": "GlobalScoutingRadarDesktop/2.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def send_windows_toast(title: str, message: str, click_url: str | None = None) -> None:
    """Best-effort Windows toast notification (winotify -> PowerShell fallback -> console)."""
    try:
        from winotify import Notification  # type: ignore[import-not-found]

        toast = Notification(app_id="Global Scouting Radar", title=title, msg=message, duration="short")
        if click_url:
            toast.add_actions(label="Open Radar", launch=click_url)
        toast.show()
        return
    except Exception:
        pass

    if sys.platform == "win32":
        safe_t = title.replace("'", "''")
        safe_m = message.replace("'", "''")
        ps = (
            "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null;"
            "$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
            f"$t.GetElementsByTagName('text')[0].AppendChild($t.CreateTextNode('{safe_t}')) | Out-Null;"
            f"$t.GetElementsByTagName('text')[1].AppendChild($t.CreateTextNode('{safe_m}')) | Out-Null;"
            "$n = [Windows.UI.Notifications.ToastNotification]::new($t);"
            "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Global Scouting Radar').Show($n);"
        )
        try:
            subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        except Exception:
            pass

    print(f"[Alert] {title}: {message}")


def make_tray_icon(status_color: str = "#7C3AED") -> Any:
    """Generate a crisp dark-mode purple/emerald/amber/rose radar icon for the Windows tray."""
    if Image is None or ImageDraw is None:
        return None
    img = Image.new("RGBA", (64, 64), (13, 13, 13, 255))
    draw = ImageDraw.Draw(img)
    # Outer ring in signature purple
    draw.ellipse((4, 4, 60, 60), outline=(124, 58, 237, 255), width=5)
    # Inner radar crosshairs
    draw.line((32, 12, 32, 52), fill=(124, 58, 237, 130), width=2)
    draw.line((12, 32, 52, 32), fill=(124, 58, 237, 130), width=2)
    # Center health status dot
    hex_c = status_color.lstrip("#")
    rgb = tuple(int(hex_c[i : i + 2], 16) for i in (0, 2, 4))
    draw.ellipse((21, 21, 43, 43), fill=rgb + (255,), outline=(255, 255, 255, 230), width=2)
    return img


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return


def start_local_static_server(root_dir: Path) -> tuple[socketserver.TCPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(root_dir))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


class ScoutingRadarDesktop:
    def __init__(self) -> None:
        self.cfg = load_config()
        self.window: Any = None
        self.tray: Any = None
        self._stop_event = threading.Event()
        self.seen_ids: set[str] = self._load_seen_ids()

        # Live health telemetry state
        self.health_pct: float | None = None
        self.health_label: str = "Health: checking…"
        self.live_roles_count: int = 0
        self.triage_count: int = 0
        self.pw_recovered: int = 0
        self._last_health_alert_below: bool = False

        self.httpd, self.local_port = start_local_static_server(PROJECT_ROOT)

    def _load_seen_ids(self) -> set[str]:
        if not STATE_PATH.exists():
            return set()
        try:
            data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            return set(data) if isinstance(data, list) else set()
        except Exception:
            return set()

    def _save_seen_ids(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        STATE_PATH.write_text(json.dumps(sorted(self.seen_ids), indent=2), encoding="utf-8")

    def _status_color(self) -> str:
        if self.health_pct is None:
            return "#7C3AED"
        if self.health_pct >= 90.0:
            return "#10b981"
        if self.health_pct >= 80.0:
            return "#f59e0b"
        return "#ef4444"

    def _update_tray_appearance(self) -> None:
        if self.tray is None:
            return
        try:
            icon_img = make_tray_icon(self._status_color())
            if icon_img is not None:
                self.tray.icon = icon_img
            pct_str = f"{self.health_pct:.1f}%" if self.health_pct is not None else "syncing"
            self.tray.title = f"Scouting Radar • {pct_str} • {self.live_roles_count} live roles"
            self.tray.update_menu()
        except Exception:
            pass

    def poll_once(self, manual: bool = False) -> dict[str, Any]:
        feed_url = str(self.cfg.get("feed_url") or DEFAULT_FEED_URL)
        cov_url = resolve_coverage_url(self.cfg)
        summary: dict[str, Any] = {"new_roles": 0, "health_pct": None}

        # 1. Poll live roles feed (opportunities.json)
        feed_data = fetch_json(feed_url)
        if isinstance(feed_data, dict):
            opps = feed_data.get("opportunities") or []
            direct_opps = [o for o in opps if isinstance(o, dict) and o.get("source_type") == "direct_club_scrape"]
            self.live_roles_count = len(direct_opps) if direct_opps else len(opps)

            new_direct = [o for o in direct_opps if o.get("id") and o["id"] not in self.seen_ids]
            if self.seen_ids and new_direct and self.cfg.get("notify_new_roles", True):
                top_lines = ", ".join(f"{o.get('org')}: {o.get('title')}" for o in new_direct[:2])
                extra = f" (+{len(new_direct) - 2} more)" if len(new_direct) > 2 else ""
                send_windows_toast(
                    f"{len(new_direct)} New Scouting Role{'s' if len(new_direct) != 1 else ''}",
                    f"{top_lines}{extra}",
                    click_url=new_direct[0].get("url"),
                )
            for o in direct_opps:
                if o.get("id"):
                    self.seen_ids.add(str(o["id"]))
            self._save_seen_ids()
            summary["new_roles"] = len(new_direct)

        # 2. Poll live coverage & scraper health (coverage_summary.json)
        cov_data = fetch_json(cov_url)
        if isinstance(cov_data, dict) and isinstance(cov_data.get("headline"), dict):
            hl = cov_data["headline"]
            mapped_pct = float(hl.get("verified_working_pct_mapped", hl.get("verified_working_pct_all", 0.0)))
            verified = int(hl.get("verified_working", 0))
            mapped = int(hl.get("mapped_clubs", hl.get("total_clubs", 0)))
            self.health_pct = mapped_pct
            self.triage_count = int(hl.get("fail_blocked_http", 0)) + int(hl.get("warn_silent_empty", 0))
            self.pw_recovered = int(hl.get("playwright_recovered", 0))
            self.health_label = (
                f"Health: {mapped_pct:.1f}% ({verified}/{mapped}) | "
                f"{self.live_roles_count} roles | {self.triage_count} triage"
            )
            summary["health_pct"] = mapped_pct

            min_pct = float(self.cfg.get("min_health_alert_pct", 85.0))
            if self.cfg.get("notify_health_drop", True) and mapped_pct < min_pct:
                if not self._last_health_alert_below:
                    send_windows_toast(
                        f"Scouting Feed Health Dropped ({mapped_pct:.1f}%)",
                        f"{self.triage_count} clubs in triage queue. Open Coverage & Health to inspect.",
                        click_url=DEFAULT_ACTIONS_URL,
                    )
                    self._last_health_alert_below = True
            else:
                self._last_health_alert_below = False
        elif manual:
            self.health_label = "Health: coverage_summary.json unreachable"

        self._update_tray_appearance()

        # Push fresh coverage refresh to open webview if visible
        if self.window is not None:
            try:
                self.window.evaluate_js(
                    f"window.GSRHealth && window.GSRHealth.setCoverageUrl({json.dumps(cov_url)});"
                )
            except Exception:
                pass

        if manual:
            pct_txt = f"{self.health_pct:.1f}%" if self.health_pct is not None else "N/A"
            send_windows_toast(
                "Scouting Radar Synced",
                f"Health: {pct_txt} | {self.live_roles_count} direct roles | {self.triage_count} triage.",
            )
        return summary

    def _poll_loop(self) -> None:
        self.poll_once(manual=False)
        interval_sec = max(120, int(self.cfg.get("poll_interval_minutes", 30)) * 60)
        while not self._stop_event.wait(interval_sec):
            self.poll_once(manual=False)

    def show_window(self, open_health_tab: bool = False) -> None:
        if self.window is None:
            return
        try:
            self.window.show()
            self.window.restore()
            if open_health_tab:
                cov_url = resolve_coverage_url(self.cfg)
                self.window.evaluate_js(
                    f"if (window.GSRHealth) {{ window.GSR_COVERAGE_URL = {json.dumps(cov_url)}; window.GSRHealth.open('overview'); }}"
                )
        except Exception:
            pass

    def toggle_on_top(self) -> None:
        new_val = not bool(self.cfg.get("always_on_top", False))
        self.cfg["always_on_top"] = new_val
        save_config(self.cfg)
        if self.window is not None:
            try:
                self.window.on_top = new_val
            except Exception:
                pass
        if self.tray is not None:
            self.tray.update_menu()

    def quit_app(self) -> None:
        self._stop_event.set()
        try:
            self.httpd.shutdown()
        except Exception:
            pass
        if self.tray is not None:
            try:
                self.tray.stop()
            except Exception:
                pass
        if self.window is not None:
            try:
                self.window.destroy()
            except Exception:
                pass

    def _start_tray(self) -> None:
        if pystray is None:
            return
        menu = pystray.Menu(
            pystray.MenuItem(lambda _: self.health_label, None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Open Radar Map", lambda *_: self.show_window(open_health_tab=False), default=True),
            pystray.MenuItem("Open Coverage & Health Tab", lambda *_: self.show_window(open_health_tab=True)),
            pystray.MenuItem(
                "Check Feed & Health Now",
                lambda *_: threading.Thread(target=self.poll_once, kwargs={"manual": True}, daemon=True).start(),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Always on Top",
                lambda *_: self.toggle_on_top(),
                checked=lambda _: bool(self.cfg.get("always_on_top", False)),
            ),
            pystray.MenuItem("Open GitHub Actions", lambda *_: webbrowser.open(DEFAULT_ACTIONS_URL)),
            pystray.MenuItem("Open Config Folder", lambda *_: os.startfile(str(CONFIG_DIR)) if sys.platform == "win32" else None),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", lambda *_: self.quit_app()),
        )
        self.tray = pystray.Icon(
            "global_scouting_radar",
            make_tray_icon("#7C3AED"),
            "Global Scouting Radar",
            menu,
        )
        threading.Thread(target=self.tray.run, daemon=True).start()

    def run(self) -> None:
        if webview is None:
            print("Missing dependency: install with `pip install pywebview pystray pillow requests`", file=sys.stderr)
            sys.exit(1)

        map_url = f"http://127.0.0.1:{self.local_port}/frontend/global-scouting-map.html"
        self.window = webview.create_window(
            "Global Football Scouting & Analysis Radar",
            url=map_url,
            width=int(self.cfg.get("window_width", 1240)),
            height=int(self.cfg.get("window_height", 780)),
            on_top=bool(self.cfg.get("always_on_top", False)),
            background_color="#0d0d0d",
        )

        # Hide to tray instead of quitting when clicking X (if tray is available)
        def _on_closing() -> bool:
            if self.tray is not None and not self._stop_event.is_set():
                self.window.hide()
                return False
            return True

        def _on_loaded() -> None:
            cov_url = resolve_coverage_url(self.cfg)
            try:
                self.window.evaluate_js(f"window.GSR_COVERAGE_URL = {json.dumps(cov_url)};")
            except Exception:
                pass

        self.window.events.closing += _on_closing
        self.window.events.loaded += _on_loaded

        self._start_tray()
        threading.Thread(target=self._poll_loop, daemon=True).start()
        webview.start()


if __name__ == "__main__":
    ScoutingRadarDesktop().run()
