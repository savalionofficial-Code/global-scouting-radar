from __future__ import annotations

import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import urllib.request
from pathlib import Path
from typing import Any

import pystray
import webview
from PIL import Image, ImageDraw
from winotify import Notification, audio

APP_NAME = "Global Scouting Radar"
HTML_FILENAME = "global-scouting-map.html"
DEFAULT_LOCAL_PORT = 18472  # Fixed port preserves WebView2 localStorage across restarts

APP_DATA_DIR = Path(os.environ.get("APPDATA", Path.home())) / "GlobalScoutingRadar"
APP_DATA_DIR.mkdir(parents=True, exist_ok=True)

CONFIG_PATH = APP_DATA_DIR / "config.json"
STATE_PATH = APP_DATA_DIR / "state.json"
ICON_PATH = APP_DATA_DIR / "radar_icon.png"
WEBVIEW_STORAGE_DIR = APP_DATA_DIR / "webview_storage"
WEBVIEW_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_CONFIG: dict[str, Any] = {
    "feed_url": "",
    "remote_app_url": "",
    "poll_interval_minutes": 30,
    "widget_on_top": True,
    "alert_filter": "all",  # "all" | "paid" | "volunteer" | "intern"
    "mute_sound": False,
}


def get_frontend_dir() -> Path:
    """Resolve folder containing global-scouting-map.html (repo layout or PyInstaller)."""
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        candidates.extend([exe_dir, exe_dir / "frontend"])
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.extend([Path(meipass), Path(meipass) / "frontend"])

    script_dir = Path(__file__).resolve().parent
    candidates.extend([script_dir, script_dir.parent / "frontend", script_dir.parent])

    for folder in candidates:
        if (folder / HTML_FILENAME).exists():
            return folder
    return script_dir.parent / "frontend"


def load_json(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def save_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def ensure_app_icon() -> Image.Image:
    """Generate and cache a crisp radar PNG icon (winotify requires an absolute path)."""
    img = Image.new("RGBA", (128, 128), (11, 17, 32, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse((12, 12, 116, 116), outline=(16, 185, 129, 255), width=8)
    draw.ellipse((32, 32, 96, 96), outline=(34, 211, 238, 220), width=5)
    draw.ellipse((52, 52, 76, 76), fill=(16, 185, 129, 255))
    img.save(ICON_PATH, format="PNG")
    return img


class QuietHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return


class ReusableThreadingTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def start_local_server(directory: Path) -> tuple[ReusableThreadingTCPServer, str]:
    handler = functools.partial(QuietHTTPRequestHandler, directory=str(directory))
    try:
        httpd = ReusableThreadingTCPServer(("127.0.0.1", DEFAULT_LOCAL_PORT), handler)
    except OSError:
        httpd = ReusableThreadingTCPServer(("127.0.0.1", 0), handler)

    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, f"http://127.0.0.1:{port}/{HTML_FILENAME}"


class ScoutingRadarController:
    def __init__(self, base_url: str, config: dict[str, Any]) -> None:
        self.base_url = base_url
        self.config = config
        self.state = load_json(STATE_PATH, {"seen_ids": []})
        self.seen_ids: set[str] = set(self.state.get("seen_ids", []))

        self.widget_window: webview.Window | None = None
        self.full_window: webview.Window | None = None
        self.tray_icon: pystray.Icon | None = None

        self.widget_visible: bool = True
        self.full_visible: bool = False
        self.is_quitting: bool = False
        self.stop_event = threading.Event()
        self.check_now_event = threading.Event()
        self._lock = threading.Lock()

    def show_full_app(self, *_: Any) -> None:
        if not self.full_window:
            return
        self.full_window.show()
        self.full_window.restore()
        self.full_visible = True

    def hide_full_app(self, *_: Any) -> None:
        if not self.full_window:
            return
        self.full_window.hide()
        self.full_visible = False

    def toggle_widget(self, *_: Any) -> None:
        if not self.widget_window:
            return
        if self.widget_visible:
            self.widget_window.hide()
            self.widget_visible = False
        else:
            self.widget_window.show()
            self.widget_window.restore()
            self.widget_visible = True

    def toggle_widget_on_top(self, *_: Any) -> None:
        new_state = not bool(self.config.get("widget_on_top", True))
        self.config["widget_on_top"] = new_state
        save_json(CONFIG_PATH, self.config)
        if self.widget_window:
            self.widget_window.on_top = new_state

    def set_alert_filter(self, mode: str) -> None:
        self.config["alert_filter"] = mode
        save_json(CONFIG_PATH, self.config)

    def trigger_manual_check(self, *_: Any) -> None:
        self.check_now_event.set()

    def on_widget_closing(self) -> bool:
        if self.is_quitting:
            return True
        if self.widget_window:
            self.widget_window.hide()
            self.widget_visible = False
        return False

    def on_full_closing(self) -> bool:
        if self.is_quitting:
            return True
        if self.full_window:
            self.full_window.hide()
            self.full_visible = False
        return False

    def push_refresh_to_views(self, feed_url: str | None = None) -> None:
        arg = json.dumps(feed_url) if feed_url else ""
        js = f"window.refreshOpportunities && window.refreshOpportunities({arg});"
        for win in (self.widget_window, self.full_window):
            if win is None:
                continue
            try:
                win.evaluate_js(js)
            except Exception:
                pass

    def send_toast(
        self,
        title: str,
        message: str,
        action_label: str | None = None,
        action_url: str | None = None,
    ) -> None:
        try:
            toast = Notification(
                app_id=APP_NAME,
                title=title,
                msg=message,
                duration="short",
                icon=str(ICON_PATH.resolve()),
            )
            if not self.config.get("mute_sound", False):
                toast.set_audio(audio.Default, loop=False)
            if action_label and action_url and action_url.startswith(("http://", "https://")):
                toast.add_actions(label=action_label, launch=action_url)
            toast.show()
        except Exception as exc:
            print(f"[Toast Error] {exc}", file=sys.stderr)

    @staticmethod
    def _extract_items(payload: Any) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            return [x for x in payload if isinstance(x, dict)]
        if isinstance(payload, dict):
            for key in ("opportunities", "items", "data"):
                val = payload.get(key)
                if isinstance(val, list):
                    return [x for x in val if isinstance(x, dict)]
        return []

    def _matches_alert_filter(self, item: dict[str, Any]) -> bool:
        mode = self.config.get("alert_filter", "all")
        if mode == "all":
            return True
        track = str(
            item.get("roleTrack")
            or item.get("role_track")
            or item.get("compensation")
            or item.get("type")
            or ""
        ).lower()
        return mode in track

    def check_feed_once(self, manual: bool = False) -> None:
        feed_url = str(self.config.get("feed_url", "")).strip()
        if not feed_url:
            if manual:
                self.push_refresh_to_views()
                self.send_toast(
                    "Feed URL Not Configured",
                    f"Add your opportunities.json URL in:\n{CONFIG_PATH}",
                )
            return

        req = urllib.request.Request(
            f"{feed_url}{'&' if '?' in feed_url else '?'}t={int(os.times().elapsed * 1000)}",
            headers={"User-Agent": "GlobalScoutingRadar/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8")
            items = self._extract_items(json.loads(raw))
        except Exception as exc:
            if manual:
                self.send_toast("Feed Sync Failed", f"Could not reach feed:\n{exc}")
            return

        if not items:
            return

        with self._lock:
            current_ids = {
                str(i.get("id") or f"{i.get('org', '')}-{i.get('title', '')}")
                for i in items
            }

            if not self.seen_ids:
                self.seen_ids = current_ids
                save_json(STATE_PATH, {"seen_ids": sorted(self.seen_ids)})
                self.push_refresh_to_views(feed_url)
                if manual:
                    self.send_toast(
                        "Feed Connected",
                        f"Synced {len(items)} opportunities. Alerts active for new listings.",
                    )
                return

            new_items = [
                i
                for i in items
                if str(i.get("id") or f"{i.get('org', '')}-{i.get('title', '')}")
                not in self.seen_ids
            ]

            if new_items:
                self.seen_ids.update(current_ids)
                save_json(STATE_PATH, {"seen_ids": sorted(self.seen_ids)})
                self.push_refresh_to_views(feed_url)

                alertable = [i for i in new_items if self._matches_alert_filter(i)]
                if len(alertable) == 0:
                    return
                elif len(alertable) <= 3:
                    for item in alertable:
                        track = str(item.get("roleTrack") or item.get("compensation") or "").upper()
                        org = item.get("org") or item.get("organization") or "Club / Org"
                        title = item.get("title") or "New Scouting Role"
                        loc = item.get("location") or item.get("continent") or "Global"
                        url = item.get("url") or item.get("applyUrl") or ""
                        badge = f"[{track}] " if track else ""
                        self.send_toast(
                            f"{badge}{title}",
                            f"{org} · {loc}",
                            action_label="Open Listing" if url else None,
                            action_url=url or None,
                        )
                else:
                    self.send_toast(
                        f"{len(alertable)} New Scouting Opportunities",
                        "Multiple new roles matched your radar filter. Open the map to review.",
                    )
            elif manual:
                self.push_refresh_to_views(feed_url)
                self.send_toast(
                    "Radar Up to Date",
                    f"Checked {len(items)} listings — no new opportunities yet.",
                )

    def poll_loop(self) -> None:
        if self.stop_event.wait(4):
            return
        self.check_feed_once(manual=False)

        while not self.stop_event.is_set():
            interval_sec = max(60, int(self.config.get("poll_interval_minutes", 30)) * 60)
            triggered = self.check_now_event.wait(timeout=interval_sec)
            if self.stop_event.is_set():
                break
            if triggered:
                self.check_now_event.clear()
                self.check_feed_once(manual=True)
            else:
                self.check_feed_once(manual=False)

    def quit_app(self, *_: Any) -> None:
        self.is_quitting = True
        self.stop_event.set()
        self.check_now_event.set()
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        for win in list(webview.windows):
            try:
                win.destroy()
            except Exception:
                pass


class DesktopJSBridge:
    """Exposed to JavaScript as window.pywebview.api.*"""

    def __init__(self, controller: ScoutingRadarController) -> None:
        self._ctrl = controller

    def open_full_app(self) -> dict[str, bool]:
        self._ctrl.show_full_app()
        return {"ok": True}

    def hide_widget(self) -> dict[str, bool]:
        if self._ctrl.widget_window:
            self._ctrl.widget_window.hide()
            self._ctrl.widget_visible = False
        return {"ok": True}

    def set_feed_url(self, url: str) -> dict[str, Any]:
        cleaned = (url or "").strip()
        self._ctrl.config["feed_url"] = cleaned
        save_json(CONFIG_PATH, self._ctrl.config)
        self._ctrl.trigger_manual_check()
        return {"ok": True, "feed_url": cleaned}

    def check_now(self) -> dict[str, bool]:
        self._ctrl.trigger_manual_check()
        return {"ok": True}


def build_tray(controller: ScoutingRadarController, icon_img: Image.Image) -> pystray.Icon:
    alert_submenu = pystray.Menu(
        pystray.MenuItem(
            "All Roles",
            lambda icon, item: controller.set_alert_filter("all"),
            checked=lambda item: controller.config.get("alert_filter", "all") == "all",
            radio=True,
        ),
        pystray.MenuItem(
            "Paid Only",
            lambda icon, item: controller.set_alert_filter("paid"),
            checked=lambda item: controller.config.get("alert_filter") == "paid",
            radio=True,
        ),
        pystray.MenuItem(
            "Volunteer Only",
            lambda icon, item: controller.set_alert_filter("volunteer"),
            checked=lambda item: controller.config.get("alert_filter") == "volunteer",
            radio=True,
        ),
        pystray.MenuItem(
            "Internships Only",
            lambda icon, item: controller.set_alert_filter("intern"),
            checked=lambda item: controller.config.get("alert_filter") == "intern",
            radio=True,
        ),
    )

    menu = pystray.Menu(
        pystray.MenuItem("Open Full Map", controller.show_full_app, default=True),
        pystray.MenuItem(
            "Show Desktop Widget",
            controller.toggle_widget,
            checked=lambda item: controller.widget_visible,
        ),
        pystray.MenuItem(
            "Widget Always on Top",
            controller.toggle_widget_on_top,
            checked=lambda item: bool(controller.config.get("widget_on_top", True)),
        ),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Check Feed Now", controller.trigger_manual_check),
        pystray.MenuItem("Alert Filter", alert_submenu),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", controller.quit_app),
    )
    return pystray.Icon("GlobalScoutingRadar", icon_img, APP_NAME, menu)


def compute_widget_position(width: int, height: int) -> tuple[int, int]:
    try:
        if webview.screens:
            screen = webview.screens[0]
            x = max(20, int(screen.width - width - 28))
            y = max(20, int(screen.height - height - 72))
            return x, y
    except Exception:
        pass
    return 40, 40


def main() -> None:
    config = {**DEFAULT_CONFIG, **load_json(CONFIG_PATH, {})}
    save_json(CONFIG_PATH, config)
    icon_img = ensure_app_icon()

    frontend_dir = get_frontend_dir()
    httpd: ReusableThreadingTCPServer | None = None

    remote_url = str(config.get("remote_app_url", "")).strip()
    if remote_url:
        base_url = remote_url
    else:
        if not (frontend_dir / HTML_FILENAME).exists():
            raise FileNotFoundError(
                f"Could not find '{HTML_FILENAME}' in {frontend_dir}."
            )
        httpd, base_url = start_local_server(frontend_dir)

    controller = ScoutingRadarController(base_url, config)
    js_bridge = DesktopJSBridge(controller)

    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True

    widget_w, widget_h = 430, 360
    wx, wy = compute_widget_position(widget_w, widget_h)
    widget_url = f"{base_url}{'&' if '?' in base_url else '?'}mode=widget"

    controller.widget_window = webview.create_window(
        title=f"{APP_NAME} — Widget",
        url=widget_url,
        js_api=js_bridge,
        width=widget_w,
        height=widget_h,
        x=wx,
        y=wy,
        min_size=(340, 260),
        resizable=True,
        frameless=True,
        easy_drag=False,
        shadow=True,
        on_top=bool(config.get("widget_on_top", True)),
        background_color="#0b1120",
    )
    controller.widget_window.events.closing += controller.on_widget_closing

    controller.full_window = webview.create_window(
        title=APP_NAME,
        url=base_url,
        js_api=js_bridge,
        width=1360,
        height=860,
        min_size=(960, 620),
        hidden=True,
        resizable=True,
        background_color="#0b1120",
    )
    controller.full_window.events.closing += controller.on_full_closing

    controller.tray_icon = build_tray(controller, icon_img)
    threading.Thread(target=controller.tray_icon.run, daemon=True).start()
    threading.Thread(target=controller.poll_loop, daemon=True).start()

    try:
        webview.start(
            private_mode=False,
            storage_path=str(WEBVIEW_STORAGE_DIR),
        )
    finally:
        controller.is_quitting = True
        controller.stop_event.set()
        if controller.tray_icon:
            try:
                controller.tray_icon.stop()
            except Exception:
                pass
        if httpd:
            httpd.shutdown()


if __name__ == "__main__":
    main()
