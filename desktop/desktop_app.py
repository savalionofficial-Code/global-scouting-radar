#!/usr/bin/env python3
"""
Global Football Scouting & Analysis Radar -- Windows Dual-Window Desktop App (v3.0)
===================================================================================
Companion Widget v3 (Collapsed Ambient Pill <-> Expandable Triage Cockpit) +
Full Desktop Map sharing WebView2 localStorage natively on 127.0.0.1:18472.
"""

from __future__ import annotations

import email.parser
import email.policy
import functools
import http.server
import json
import os
import posixpath
import re
import socketserver
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import pystray
import webview
from PIL import Image, ImageDraw

_REPO_ROOT_HINT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT_HINT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT_HINT))
try:
    from registry_tools import cv_matcher  # type: ignore[import-not-found]
except Exception:
    cv_matcher = None  # type: ignore[assignment]

try:
    from winotify import Notification, audio
except ImportError:
    Notification = None  # type: ignore[assignment]
    audio = None  # type: ignore[assignment]

APP_NAME = "Global Scouting Radar"
try:
    import native_splash as _native_splash
except Exception:
    try:
        from desktop import native_splash as _native_splash
    except Exception:
        _native_splash = None

HTML_FILENAME = "global-scouting-map.html"
WIDGET_HTML_FILENAME = "widget.html"
DEFAULT_LOCAL_PORT = 18472  # Fixed port preserves shared WebView2 localStorage across restarts

WIDGET_COLLAPSED_W, WIDGET_COLLAPSED_H = 304, 46
WIDGET_EXPANDED_W, WIDGET_EXPANDED_H = 408, 560

DEFAULT_FEED_URL = (
    "https://savalionofficial-code.github.io/global-scouting-radar/data/opportunities.json"
)
DEFAULT_COVERAGE_URL = (
    "https://savalionofficial-code.github.io/global-scouting-radar/data/coverage_summary.json"
)
DEFAULT_ACTIONS_URL = (
    "https://github.com/savalionofficial-Code/global-scouting-radar/actions"
)

APP_DATA_DIR = Path(os.environ.get("APPDATA", Path.home())) / "GlobalScoutingRadar"
APP_DATA_DIR.mkdir(parents=True, exist_ok=True)

CONFIG_PATH = APP_DATA_DIR / "config.json"
STATE_PATH = APP_DATA_DIR / "state.json"
OUTREACH_SYNC_PATH = APP_DATA_DIR / "outreach_sync.json"
USER_STORE_PATH = APP_DATA_DIR / "user_store.json"
SPLASH_HTML_FILENAME = "splash.html"
SPLASH_W = 460
SPLASH_H = 290
ICON_PATH = APP_DATA_DIR / "radar_icon.png"
WEBVIEW_STORAGE_DIR = APP_DATA_DIR / "webview_storage"
WEBVIEW_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_CONFIG: dict[str, Any] = {
    "feed_url": DEFAULT_FEED_URL,
    "coverage_url": "",
    "remote_app_url": "",
    "poll_interval_minutes": 30,
    "widget_on_top": True,
    "widget_start_expanded": False,
    "alert_filter": "all",
    "mute_sound": False,
    "notify_health_drop": True,
    "min_health_alert_pct": 85.0,
    "notify_outreach_due": True,
    "outreach_digest_hour": 9,
    "show_boot_splash": True,
    "boot_splash_min_ms": 3350,
}


def get_project_dirs() -> tuple[Path, Path]:
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        candidates.extend([exe_dir, exe_dir / "frontend"])
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.extend([Path(meipass), Path(meipass) / "frontend"])

    script_dir = Path(__file__).resolve().parent
    candidates.extend([script_dir / "frontend", script_dir.parent / "frontend", script_dir, script_dir.parent])

    frontend_dir = script_dir.parent / "frontend"
    for folder in candidates:
        if (folder / HTML_FILENAME).exists():
            frontend_dir = folder
            break

    data_candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        data_candidates.extend([
            Path.cwd() / "data",
            exe_dir / "data",
            exe_dir.parent / "data",
        ])
    data_candidates.extend([
        frontend_dir.parent / "data",
        script_dir.parent / "data",
        frontend_dir / "data",
    ])
    data_dir = data_candidates[0]
    for d in data_candidates:
        if d.exists():
            data_dir = d
            break

    return frontend_dir, data_dir


def load_json(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def resolve_feed_url(config: dict[str, Any]) -> str:
    url = str(config.get("feed_url") or "").strip()
    return url or DEFAULT_FEED_URL


def resolve_coverage_url(config: dict[str, Any]) -> str:
    explicit = str(config.get("coverage_url") or "").strip()
    if explicit:
        return explicit
    feed_url = resolve_feed_url(config)
    if "opportunities.json" in feed_url:
        return feed_url.replace("opportunities.json", "coverage_summary.json")
    return DEFAULT_COVERAGE_URL


def make_radar_icon(status_color: str = "#7C3AED", save_png: bool = False) -> Image.Image:
    import math as _math

    ss = 256
    cx = cy = ss // 2
    pad = 10
    max_r = (ss // 2) - pad - 10
    img = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")
    draw.rounded_rectangle(
        (pad, pad, ss - pad, ss - pad),
        radius=56,
        fill=(15, 13, 27, 255),
        outline=(124, 58, 237, 245),
        width=7,
    )
    sweep_box = (cx - max_r, cy - max_r, cx + max_r, cy + max_r)
    draw.pieslice(sweep_box, start=270, end=330, fill=(34, 211, 238, 68))
    draw.pieslice(sweep_box, start=295, end=330, fill=(34, 211, 238, 102))
    draw.ellipse(sweep_box, outline=(139, 92, 246, 225), width=6)
    r2 = int(max_r * 0.66)
    draw.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), outline=(167, 139, 250, 145), width=4)
    r3 = int(max_r * 0.34)
    draw.ellipse((cx - r3, cy - r3, cx + r3, cy + r3), outline=(34, 211, 238, 155), width=3)
    draw.line((cx, cy - max_r, cx, cy + max_r), fill=(167, 139, 250, 90), width=3)
    draw.line((cx - max_r, cy, cx + max_r, cy), fill=(167, 139, 250, 90), width=3)
    ang = _math.radians(330)
    draw.line(
        (cx, cy, cx + int(_math.cos(ang) * max_r), cy + int(_math.sin(ang) * max_r)),
        fill=(34, 211, 238, 245),
        width=5,
    )
    for dx, dy, br, col in (
        (0.56, -0.52, 11, (34, 211, 238, 255)),
        (-0.48, -0.34, 9, (196, 181, 253, 245)),
        (0.36, 0.48, 9, (52, 211, 153, 245)),
    ):
        bx, by = cx + int(max_r * dx), cy + int(max_r * dy)
        draw.ellipse((bx - br, by - br, bx + br, by + br), fill=col)
    hx = str(status_color or "#7C3AED").lstrip("#")
    if len(hx) != 6:
        hx = "7C3AED"
    rgb = tuple(int(hx[i : i + 2], 16) for i in (0, 2, 4))
    cr = 22
    draw.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), fill=rgb + (255,), outline=(255, 255, 255, 245), width=5)
    out = img.resize((128, 128), Image.Resampling.LANCZOS)
    if save_png:
        try:
            out.save(ICON_PATH, format="PNG")
        except Exception:
            pass
    return out


# === GSR_UI_PREFS_START ===
DEFAULT_UI_PREFS: dict[str, Any] = {
    "schema_version": "1.0",
    "theme": "plain",
    "skin": "plain_purple",
    "pattern_intensity": "balanced",
    "sync_map_basemap": True,
    "reduced_effects": False,
}

VALID_UI_THEMES = {"plain", "gloss", "swirl", "tactical", "carbon"}
VALID_UI_SKINS: dict[str, str] = {
    "plain_light": "plain", "plain_dark": "plain", "plain_blue": "plain", "plain_purple": "plain", "plain_red": "plain",
    "gloss_pearl": "gloss", "gloss_obsidian": "gloss", "gloss_sapphire": "gloss", "gloss_emerald": "gloss", "gloss_ruby": "gloss",
    "swirl_aurora": "swirl", "swirl_ocean": "swirl", "swirl_solar": "swirl", "swirl_botanical": "swirl", "swirl_nebula": "swirl",
    "tactical_turf": "tactical", "tactical_chalk": "tactical", "tactical_blueprint": "tactical", "tactical_parchment": "tactical", "tactical_var": "tactical",
    "carbon_stealth": "carbon", "carbon_titanium": "carbon", "carbon_volt": "carbon", "carbon_cobalt": "carbon", "carbon_crimson": "carbon",
}


def get_default_ui_prefs_path() -> Path:
    import os as _os
    if cv_matcher is not None and hasattr(cv_matcher, "APP_DATA_DIR"):
        return Path(cv_matcher.APP_DATA_DIR) / "ui_prefs.json"
    base = Path(_os.environ.get("APPDATA") or (Path.home() / ".local" / "share"))
    return base / "GlobalScoutingRadar" / "ui_prefs.json"


def normalize_ui_prefs(raw: Any) -> dict[str, Any]:
    src = raw if isinstance(raw, dict) else {}
    skin = str(src.get("skin") or DEFAULT_UI_PREFS["skin"]).strip().lower()
    if skin not in VALID_UI_SKINS:
        skin = str(DEFAULT_UI_PREFS["skin"])
    theme = VALID_UI_SKINS[skin]
    pat = str(src.get("pattern_intensity") or DEFAULT_UI_PREFS["pattern_intensity"]).strip().lower()
    if pat not in ("subtle", "balanced", "vivid"):
        pat = "balanced"
    return {
        "schema_version": "1.0",
        "theme": theme,
        "skin": skin,
        "pattern_intensity": pat,
        "sync_map_basemap": bool(src.get("sync_map_basemap", True)),
        "reduced_effects": bool(src.get("reduced_effects", False)),
    }


def load_ui_prefs_file(prefs_path: Path | None = None) -> dict[str, Any]:
    p = prefs_path or get_default_ui_prefs_path()
    if p.exists():
        try:
            return normalize_ui_prefs(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            pass
    return dict(DEFAULT_UI_PREFS)


def save_ui_prefs_file(raw: Any, prefs_path: Path | None = None) -> dict[str, Any]:
    norm = normalize_ui_prefs(raw)
    p = prefs_path or get_default_ui_prefs_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(norm, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return norm
# === GSR_UI_PREFS_END ===

# === GSR_OUTREACH_ALERTS_START ===
OUTREACH_TERMINAL_STATUSES = {"replied", "call_booked", "closed"}


def normalize_outreach_items(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        oid = str(item.get("id") or "").strip()
        org = str(item.get("org") or "").strip()
        name = str(item.get("contactName") or "").strip()
        if not oid and not org and not name:
            continue
        out.append({
            "id": oid or f"out_{len(out)}",
            "contactName": name or "Hiring Manager",
            "contactTitle": str(item.get("contactTitle") or "").strip(),
            "org": org or "Club",
            "roleId": str(item.get("roleId") or "").strip(),
            "roleTitle": str(item.get("roleTitle") or "").strip(),
            "status": str(item.get("status") or "drafted").strip().lower(),
            "nextFollowUpDate": str(item.get("nextFollowUpDate") or "").strip()[:10],
            "cvSlotLabel": str(item.get("cvSlotLabel") or "").strip(),
        })
    return out


def load_outreach_sync_file(sync_path: Path | None = None) -> list[dict[str, Any]]:
    p = sync_path or OUTREACH_SYNC_PATH
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("outreach"), list):
                return normalize_outreach_items(data["outreach"])
            if isinstance(data, list):
                return normalize_outreach_items(data)
        except Exception:
            pass
    return []


def save_outreach_sync_file(items: Any, sync_path: Path | None = None) -> list[dict[str, Any]]:
    norm = normalize_outreach_items(items)
    p = sync_path or OUTREACH_SYNC_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": "1.0",
        "synced_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "outreach": norm,
    }
    p.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return norm


def _parse_iso_date(s: str) -> date | None:
    try:
        parts = str(s or "").strip()[:10].split("-")
        if len(parts) != 3:
            return None
        return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except Exception:
        return None


def evaluate_outreach_alerts(
    items: list[dict[str, Any]],
    alert_state: dict[str, Any] | None = None,
    now_dt: datetime | None = None,
    digest_hour: int = 9,
    force_digest: bool = False,
    alerts_enabled: bool = True,
) -> tuple[list[dict[str, str]], dict[str, Any], dict[str, int]]:
    now = now_dt or datetime.now()
    today = now.date()
    today_str = today.isoformat()

    st_in = alert_state if isinstance(alert_state, dict) else {}
    last_digest_date = str(st_in.get("last_digest_date") or "").strip()
    raw_keys = st_in.get("notified_keys") if isinstance(st_in.get("notified_keys"), list) else []

    notified_keys: set[str] = set()
    for k in raw_keys:
        ks = str(k or "").strip()
        parts = ks.split("|")
        if len(parts) == 3:
            kd = _parse_iso_date(parts[2])
            if kd is not None and (today - kd).days <= 7:
                notified_keys.add(ks)

    overdue_items: list[tuple[dict[str, Any], int]] = []
    today_items: list[dict[str, Any]] = []

    for it in normalize_outreach_items(items):
        if it["status"] in OUTREACH_TERMINAL_STATUSES:
            continue
        due_d = _parse_iso_date(it.get("nextFollowUpDate", ""))
        if due_d is None:
            continue
        diff = (due_d - today).days
        if diff < 0:
            overdue_items.append((it, abs(diff)))
        elif diff == 0:
            today_items.append(it)

    overdue_items.sort(key=lambda pair: (-pair[1], pair[0]["org"].lower()))
    today_items.sort(key=lambda x: x["org"].lower())

    summary = {
        "overdue": len(overdue_items),
        "due_today": len(today_items),
        "total_due": len(overdue_items) + len(today_items),
        "total_contacts": len(items) if isinstance(items, list) else 0,
    }

    toasts: list[dict[str, str]] = []

    def _fmt_entry(it: dict[str, Any], over_days: int = 0) -> str:
        who = it.get("contactName") or "Contact"
        org = it.get("org") or "Club"
        tag = f"Overdue {over_days}d" if over_days > 0 else "Due Today"
        return f"{who} @ {org} ({tag})"

    want_digest = force_digest or (
        alerts_enabled
        and summary["total_due"] > 0
        and now.hour >= int(digest_hour)
        and last_digest_date != today_str
    )

    if want_digest:
        if summary["total_due"] == 0:
            if force_digest:
                toasts.append({
                    "title": "Outreach Digest: All Caught Up",
                    "message": f"0 overdue or due-today follow-ups across {summary['total_contacts']} logged contact(s).",
                })
        else:
            head_bits = []
            if summary["overdue"]:
                head_bits.append(f"{summary['overdue']} Overdue")
            if summary["due_today"]:
                head_bits.append(f"{summary['due_today']} Due Today")
            title = "Outreach Digest: " + ", ".join(head_bits)
            preview_lines = [_fmt_entry(it, d) for it, d in overdue_items[:2]]
            rem = 3 - len(preview_lines)
            if rem > 0:
                preview_lines.extend(_fmt_entry(it, 0) for it in today_items[:rem])
            extra = summary["total_due"] - len(preview_lines)
            msg = "; ".join(preview_lines) + (f" (+{extra} more)" if extra > 0 else "")
            toasts.append({"title": title, "message": msg})
            last_digest_date = today_str
            for it, _d in overdue_items:
                notified_keys.add(f"{it['id']}|overdue|{today_str}")
            for it in today_items:
                notified_keys.add(f"{it['id']}|today|{today_str}")

    elif alerts_enabled and summary["total_due"] > 0:
        fresh_over: list[tuple[dict[str, Any], int]] = []
        fresh_today: list[dict[str, Any]] = []
        for it, d in overdue_items:
            k = f"{it['id']}|overdue|{today_str}"
            if k not in notified_keys:
                fresh_over.append((it, d))
                notified_keys.add(k)
        for it in today_items:
            k = f"{it['id']}|today|{today_str}"
            if k not in notified_keys:
                fresh_today.append(it)
                notified_keys.add(k)

        total_fresh = len(fresh_over) + len(fresh_today)
        if total_fresh == 1:
            if fresh_over:
                it, d = fresh_over[0]
                toasts.append({
                    "title": f"Outreach Overdue ({d}d)",
                    "message": f"{it['contactName']} @ {it['org']}" + (f" -- {it['roleTitle']}" if it["roleTitle"] else ""),
                })
            else:
                it = fresh_today[0]
                toasts.append({
                    "title": "Outreach Follow-Up Due Today",
                    "message": f"{it['contactName']} @ {it['org']}" + (f" -- {it['roleTitle']}" if it["roleTitle"] else ""),
                })
        elif total_fresh > 1:
            preview = [_fmt_entry(it, d) for it, d in fresh_over[:2]]
            rem = 3 - len(preview)
            if rem > 0:
                preview.extend(_fmt_entry(it, 0) for it in fresh_today[:rem])
            extra = total_fresh - len(preview)
            toasts.append({
                "title": f"{total_fresh} Outreach Follow-Ups Due",
                "message": "; ".join(preview) + (f" (+{extra} more)" if extra > 0 else ""),
            })

    next_state = {
        "last_digest_date": last_digest_date,
        "notified_keys": sorted(notified_keys),
    }
    return toasts, next_state, summary
# === GSR_OUTREACH_ALERTS_END ===

# === GSR_USER_STORE_START ===
USER_STORE_ALLOWED_KEYS: tuple[str, ...] = (
    "gsr_app_crm_v1",
    "gsr_commute_home_v1",
    "gsr_home_coords",
    "gsr_coverage_summary_url_v2",
    "gsr_feed_url",
    "gsr_api_url",
    "gsr_compare_ids_v1",
    "gsr_compare_offers_v1",
    "gsr_candidate_profile_v1",
    "gsr_apply_priority_v1",
    "gsr_ppp_prefs_v1",
    "gsr_household_mode_v1",
    "gsr_stack_lang_filter_v1",
    "gsr_suitability_gates_v2",
    "gsr_display_prefs_v1",
    "gsr_urgency_filter_v1",
    "gsr_workspace_prefs_v1",
    "gsr_skill_pathways_v1",
    "gsr_motion_prefs_v1",
    "gsr_basemap_v1",
    "gsr_toolbar_layout_v1",
)
USER_STORE_ALLOWED_SET = set(USER_STORE_ALLOWED_KEYS)


def _sanitize_store_patch(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    clean: dict[str, Any] = {}
    for k, v in raw.items():
        ks = str(k or "").strip()
        if ks in USER_STORE_ALLOWED_SET:
            clean[ks] = v
    return clean


def save_user_store_file(payload: dict[str, Any], store_path: Path | None = None) -> dict[str, Any]:
    p = store_path or USER_STORE_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    data = _sanitize_store_patch(payload.get("data") if isinstance(payload, dict) else {})
    version = int(payload.get("version", 0) or 0) if isinstance(payload, dict) else 0
    doc = {
        "schema_version": "1.0",
        "version": version,
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data": data,
    }
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(p)
    return doc


def load_user_store_file(
    store_path: Path | None = None,
    ui_prefs_path: Path | None = None,
    outreach_sync_path: Path | None = None,
) -> dict[str, Any]:
    p = store_path or USER_STORE_PATH
    doc: dict[str, Any] = {"schema_version": "1.0", "version": 0, "updated_utc": "", "data": {}}
    existed = p.exists()
    if existed:
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                doc["version"] = int(raw.get("version", 0) or 0)
                doc["updated_utc"] = str(raw.get("updated_utc") or "")
                doc["data"] = _sanitize_store_patch(raw.get("data") or {})
        except Exception:
            pass

    migrated = False
    if "gsr_display_prefs_v1" not in doc["data"]:
        up = ui_prefs_path or (APP_DATA_DIR / "ui_prefs.json")
        if up.exists():
            try:
                up_raw = json.loads(up.read_text(encoding="utf-8"))
                if isinstance(up_raw, dict) and up_raw.get("skin"):
                    doc["data"]["gsr_display_prefs_v1"] = up_raw
                    migrated = True
            except Exception:
                pass

    if "gsr_app_crm_v1" not in doc["data"]:
        op = outreach_sync_path or OUTREACH_SYNC_PATH
        if op.exists():
            try:
                op_raw = json.loads(op.read_text(encoding="utf-8"))
                out_list = op_raw.get("outreach") if isinstance(op_raw, dict) else (op_raw if isinstance(op_raw, list) else [])
                if isinstance(out_list, list) and out_list:
                    doc["data"]["gsr_app_crm_v1"] = {
                        "records": {},
                        "outreach": out_list,
                        "prefs": {"hideDismissed": True},
                    }
                    migrated = True
            except Exception:
                pass

    if migrated or not existed:
        doc["version"] = max(1, doc["version"] + (1 if migrated else 0))
        doc = save_user_store_file(doc, p)
    return doc


def patch_user_store_file(
    patch: Any = None,
    delete_keys: Any = None,
    store_path: Path | None = None,
    ui_prefs_path: Path | None = None,
    outreach_sync_path: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    doc = load_user_store_file(store_path, ui_prefs_path, outreach_sync_path)
    data = dict(doc.get("data") or {})
    clean_patch = _sanitize_store_patch(patch)
    applied_patch: dict[str, Any] = {}
    for k, v in clean_patch.items():
        if data.get(k) != v:
            data[k] = v
            applied_patch[k] = v

    applied_deletes: list[str] = []
    if isinstance(delete_keys, list):
        for dk in delete_keys:
            dks = str(dk or "").strip()
            if dks in USER_STORE_ALLOWED_SET and dks in data:
                del data[dks]
                applied_deletes.append(dks)

    if applied_patch or applied_deletes:
        doc["data"] = data
        doc["version"] = int(doc.get("version", 0) or 0) + 1
        doc = save_user_store_file(doc, store_path)

    return doc, applied_patch, applied_deletes


def seed_user_store_file(
    seed_map: Any = None,
    store_path: Path | None = None,
    ui_prefs_path: Path | None = None,
    outreach_sync_path: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    doc = load_user_store_file(store_path, ui_prefs_path, outreach_sync_path)
    data = dict(doc.get("data") or {})
    clean_seed = _sanitize_store_patch(seed_map)
    added: dict[str, Any] = {}
    for k, v in clean_seed.items():
        if k not in data:
            data[k] = v
            added[k] = v

    if added:
        doc["data"] = data
        doc["version"] = int(doc.get("version", 0) or 0) + 1
        doc = save_user_store_file(doc, store_path)

    return doc, added
# === GSR_USER_STORE_END ===

# === GSR_BOOT_SPLASH_START ===
SPLASH_LIGHT_SKINS = {
    "plain_light",
    "gloss_pearl",
    "swirl_botanical",
    "tactical_parchment",
    "tactical_chalk",
}


def resolve_splash_bg_hex(ui_prefs: Any = None) -> str:
    skin = ""
    if isinstance(ui_prefs, dict):
        skin = str(ui_prefs.get("skin") or "").strip().lower()
    return "#f4f6fb" if skin in SPLASH_LIGHT_SKINS else "#0b0b11"


def compute_splash_position(
    width: int = 420,
    height: int = 250,
    screen_w: int | None = None,
    screen_h: int | None = None,
) -> tuple[int, int]:
    sw = screen_w
    sh = screen_h
    if (sw is None or sh is None) and sys.platform == "win32":
        try:
            import ctypes as _ctypes
            user32 = _ctypes.windll.user32
            sw = int(user32.GetSystemMetrics(0))
            sh = int(user32.GetSystemMetrics(1))
        except Exception:
            pass
    sw = int(sw or 1920)
    sh = int(sh or 1080)
    x = max(0, (sw - int(width)) // 2)
    y = max(0, (sh - int(height)) // 2)
    return x, y


def compute_splash_timing(
    elapsed_ms: float,
    min_ms: int = 1200,
    max_ms: int = 4500,
    widget_ready: bool = False,
) -> dict[str, Any]:
    el = max(0.0, float(elapsed_ms))
    mn = max(0, int(min_ms))
    mx = max(mn, int(max_ms))
    if el >= mx:
        return {"ready_to_close": True, "remaining_ms": 0, "reason": "max_timeout"}
    if widget_ready and el >= mn:
        return {"ready_to_close": True, "remaining_ms": 0, "reason": "min_and_ready"}
    rem = max(0, int(mn - el)) if widget_ready else max(50, int(min(mx - el, max(mn - el, 100))))
    return {"ready_to_close": False, "remaining_ms": rem, "reason": "waiting"}
# === GSR_BOOT_SPLASH_END ===




class DualRootHTTPHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".mjs": "application/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".geojson": "application/geo+json; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".html": "text/html; charset=utf-8",
        ".svg": "image/svg+xml",
    }

    _on_cv_updated: Any = None

    def __init__(self, *args: Any, frontend_dir: Path, data_dir: Path, **kwargs: Any) -> None:
        self._frontend_dir = frontend_dir.resolve()
        self._data_dir = data_dir.resolve()
        super().__init__(*args, directory=str(self._frontend_dir), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        return

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        super().end_headers()

    def translate_path(self, path: str) -> str:
        clean_path = urllib.parse.urlsplit(path).path
        norm = posixpath.normpath(urllib.parse.unquote(clean_path))
        if norm == "/data" or norm.startswith("/data/"):
            rel = norm[len("/data/") :] if norm.startswith("/data/") else ""
            parts = [p for p in rel.split("/") if p and p not in (".", "..")]
            return str(self._data_dir.joinpath(*parts))
        return super().translate_path(path)

    def _send_json(self, payload: Any, status: int = 200) -> None:
        raw_out = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(raw_out)))
        self.end_headers()
        self.wfile.write(raw_out)

    @staticmethod
    def _parse_multipart_file(content_type: str, body: bytes) -> tuple[str, bytes] | None:
        if not content_type or "multipart/form-data" not in content_type.lower():
            return None
        hdr = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
        msg = email.parser.BytesParser(policy=email.policy.default).parsebytes(hdr + body)
        if not msg.is_multipart():
            return None
        for part in msg.iter_parts():
            fname = part.get_filename()
            dname = part.get_param("name", header="content-disposition")
            if fname or dname == "file":
                return (fname or "uploaded_cv.pdf"), (part.get_payload(decode=True) or b"")
        return None

    def _resolve_opps_and_archive(self) -> tuple[Path, Path]:
        opps_p = self._data_dir / "opportunities.json"
        arch_p = self._data_dir / "cache" / "jd_archive.db"
        if not arch_p.exists():
            alt = Path.cwd() / "data" / "cache" / "jd_archive.db"
            if alt.exists():
                arch_p = alt
        return opps_p, arch_p

    def _build_spec_intel_map(self) -> dict[str, Any]:
        import sqlite3 as _sq
        _, arch_p = self._resolve_opps_and_archive()
        pub_p = self._data_dir / "scouting_history.db"
        by_id: dict[str, Any] = {}
        by_url: dict[str, Any] = {}
        by_base: dict[str, Any] = {}

        def _store(rid: str, url: str, rkey: str, obj: dict[str, Any]) -> None:
            if rid and rid not in by_id:
                by_id[rid] = obj
            if url and url not in by_url:
                by_url[url] = obj
            parts = str(rkey or "").split("|")
            if len(parts) >= 2:
                base = f"{parts[0]}|{parts[1]}"
                if base not in by_base:
                    by_base[base] = obj

        if arch_p.exists():
            try:
                conn = _sq.connect(str(arch_p))
                diff_map: dict[str, tuple[Any, Any, str]] = {}
                for rk, sf, uf, ds in conn.execute(
                    "SELECT role_key, softening_flags, urgency_flags, diff_summary "
                    "FROM jd_diffs ORDER BY diff_utc DESC, diff_id DESC"
                ):
                    if rk not in diff_map:
                        diff_map[rk] = (json.loads(sf or "[]"), json.loads(uf or "[]"), str(ds or ""))

                cnt_map = {
                    rk: int(c)
                    for rk, c in conn.execute("SELECT role_key, COUNT(*) FROM jd_snapshots GROUP BY role_key")
                }

                for rk, rid, url, skind, att_j, wc, sig_j in conn.execute(
                    "SELECT role_key, role_id, url, source_kind, attachment_urls, word_count, signals_json "
                    "FROM jd_snapshots ORDER BY captured_utc DESC, snapshot_id DESC"
                ):
                    sigs = json.loads(sig_j or "{}")
                    atts = json.loads(att_j or "[]")
                    d_soft, d_urg, d_sum = diff_map.get(rk, ([], list(sigs.get("urgency_hits") or []), ""))
                    obj = {
                        "source_kind": str(skind or "html"),
                        "word_count": int(wc or 0),
                        "snapshot_count": int(cnt_map.get(rk, 1)),
                        "essential_count": int(sigs.get("essential_count", 0)),
                        "desirable_count": int(sigs.get("desirable_count", 0)),
                        "has_attachment": bool(atts),
                        "attachment_url": atts[0] if atts else "",
                        "softening_flags": d_soft,
                        "urgency_flags": d_urg,
                        "diff_summary": d_sum,
                    }
                    _store(str(rid or ""), str(url or ""), str(rk or ""), obj)
                conn.close()
            except Exception:
                pass

        if pub_p.exists():
            try:
                pconn = _sq.connect(str(pub_p))
                has_tbl = pconn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='jd_spec_telemetry'"
                ).fetchone()
                if has_tbl:
                    for rk, rid, url, skind, wc, scnt, ec, dc, ha, au, sf, uf, ds in pconn.execute(
                        "SELECT role_key, role_id, url, source_kind, word_count, snapshot_count, "
                        "essential_count, desirable_count, has_attachment, attachment_url, "
                        "softening_flags, urgency_flags, diff_summary FROM jd_spec_telemetry"
                    ):
                        obj = {
                            "source_kind": str(skind or "html"),
                            "word_count": int(wc or 0),
                            "snapshot_count": int(scnt or 1),
                            "essential_count": int(ec or 0),
                            "desirable_count": int(dc or 0),
                            "has_attachment": bool(ha),
                            "attachment_url": str(au or ""),
                            "softening_flags": json.loads(sf or "[]"),
                            "urgency_flags": json.loads(uf or "[]"),
                            "diff_summary": str(ds or ""),
                        }
                        _store(str(rid or ""), str(url or ""), str(rk or ""), obj)
                pconn.close()
            except Exception:
                pass

        return {"ok": True, "count": len(by_id), "by_id": by_id, "by_url": by_url, "by_base": by_base}

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        split = urllib.parse.urlsplit(self.path)
        if split.path == "/api/v1/spec-intel":
            self._send_json(self._build_spec_intel_map())
            return
        if split.path == "/api/v1/user-store":
            try:
                self._send_json({"ok": True, **load_user_store_file()})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=500)
            return
        if split.path == "/api/v1/ui-prefs":
            try:
                self._send_json({"ok": True, "prefs": load_ui_prefs_file()})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=500)
            return
        if split.path == "/api/v1/cv/vault":
            if cv_matcher is None:
                self._send_json({"ok": False, "error": "cv_matcher unavailable"}, status=500)
                return
            try:
                self._send_json(cv_matcher.get_cv_vault_status())
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=500)
            return
        if split.path.startswith("/api/v1/cv/vault/") and split.path.endswith("/file"):
            if cv_matcher is None:
                self._send_json({"ok": False, "error": "cv_matcher unavailable"}, status=500)
                return
            parts = [p for p in split.path.split("/") if p]
            if len(parts) != 6:
                self._send_json({"ok": False, "error": "Invalid vault file path"}, status=400)
                return
            slot_id = parts[4]
            qs = urllib.parse.parse_qs(split.query)
            kind = (qs.get("kind") or ["real"])[0]
            try:
                fpath = cv_matcher.get_cv_slot_file_path(slot_id, kind=kind)
            except ValueError as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
                return
            if fpath is None or not fpath.exists():
                self._send_json({"ok": False, "error": "No stored CV file for this slot"}, status=404)
                return
            ext = fpath.suffix.lower()
            if ext == ".pdf":
                blob = fpath.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/pdf")
                self.send_header("Content-Disposition", f'inline; filename="{fpath.name}"')
                self.send_header("Content-Length", str(len(blob)))
                self.end_headers()
                self.wfile.write(blob)
            else:
                import html as _html
                try:
                    preview_txt = cv_matcher.read_cv_raw_text(fpath)
                except Exception:
                    preview_txt = fpath.read_text(encoding="utf-8", errors="replace")
                _ui_p = load_ui_prefs_file()
                _is_light_doc = _ui_p.get("skin") in ("plain_light", "gloss_pearl", "swirl_botanical", "tactical_parchment", "carbon_titanium")
                _doc_bg = "#f8fafc" if _is_light_doc else "#0d0d12"
                _doc_fg = "#0f172a" if _is_light_doc else "#e2e8f0"
                doc = (
                    "<!doctype html><html><head><meta charset='utf-8'>"
                    f"<style>body{{background:{_doc_bg};color:{_doc_fg};font-family:ui-monospace,Consolas,monospace;"
                    "padding:20px;line-height:1.55;white-space:pre-wrap;font-size:12.5px;}</style>"
                    f"</head><body>{_html.escape(preview_txt)}</body></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(doc)))
                self.end_headers()
                self.wfile.write(doc)
            return
        if split.path == "/api/v1/skill-gap":
            if cv_matcher is None:
                self._send_json({"ok": False, "error": "cv_matcher unavailable"}, status=500)
                return
            opps_p, arch_p = self._resolve_opps_and_archive()
            qs = urllib.parse.parse_qs(split.query)
            scope = (qs.get("scope") or ["auto"])[0]
            slot_id = (qs.get("slot_id") or [None])[0]
            inc_proj = str((qs.get("include_projection") or ["0"])[0]).lower() in ("1", "true", "yes")
            try:
                self._send_json(
                    cv_matcher.build_skill_gap_roadmap(
                        opps_path=opps_p,
                        archive_db_path=arch_p,
                        scope=scope,
                        slot_id=slot_id,
                        include_projection=inc_proj,
                    )
                )
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=500)
            return
        if split.path == "/health":
            opps_p, arch_p = self._resolve_opps_and_archive()
            cnt = 0
            try:
                if opps_p.exists():
                    d = json.loads(opps_p.read_text(encoding="utf-8"))
                    arr = d.get("opportunities", d) if isinstance(d, dict) else d
                    cnt = len(arr) if isinstance(arr, list) else 0
            except Exception:
                pass
            self._send_json({
                "status": "ok",
                "model": "Local CV Bank + Rubric/BM25 Matcher",
                "device": "in-process (jd_archive.db)" if arch_p.exists() else "in-process",
                "opportunities_indexed": cnt,
            })
            return
        super().do_GET()

    def do_POST(self) -> None:
        split = urllib.parse.urlsplit(self.path)
        path = split.path
        qs = urllib.parse.parse_qs(split.query)

        if path in ("/api/v1/user-store", "/api/v1/user-store/seed"):
            try:
                clen = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                clen = 0
            if clen <= 0 or clen > 4 * 1024 * 1024:
                self._send_json({"ok": False, "error": "Invalid store payload size"}, status=400)
                return
            try:
                payload = json.loads(self.rfile.read(clen).decode("utf-8"))
                if path == "/api/v1/user-store/seed":
                    doc, added = seed_user_store_file(payload.get("seed") if isinstance(payload, dict) else {})
                    self._send_json({"ok": True, "added": list(added.keys()), **doc})
                else:
                    doc, applied, deleted = patch_user_store_file(
                        payload.get("patch") if isinstance(payload, dict) else {},
                        payload.get("delete") if isinstance(payload, dict) else [],
                    )
                    self._send_json({"ok": True, "applied": list(applied.keys()), "deleted": deleted, **doc})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=500)
            return

        if path not in ("/api/v1/cv/parse", "/api/v1/cv/match", "/api/v1/profile/match"):
            self._send_json({"detail": f"Unknown endpoint: {path}"}, status=404)
            return

        if cv_matcher is None:
            self._send_json({"detail": "In-process cv_matcher module unavailable."}, status=500)
            return

        try:
            clen = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            clen = 0
        if clen <= 0 or clen > 15 * 1024 * 1024:
            self._send_json({"detail": "Invalid or oversized upload payload (max 15 MB)."}, status=400)
            return

        body = self.rfile.read(clen)
        opps_p, arch_p = self._resolve_opps_and_archive()
        role_track = (qs.get("role_track") or ["all"])[0]
        work_mode = (qs.get("work_mode") or ["all"])[0]
        try:
            top_k = int((qs.get("top_k") or ["12"])[0])
        except ValueError:
            top_k = 12

        if path == "/api/v1/profile/match":
            try:
                profile = json.loads(body.decode("utf-8"))
                res = cv_matcher.match_profile_against_opportunities(
                    profile,
                    opps_path=opps_p,
                    archive_db_path=arch_p,
                    role_track=role_track,
                    work_mode=work_mode,
                    top_k=top_k,
                )
                self._send_json({
                    "ai_disclosure": "In-Process Local Matcher: Scored edited profile against live opportunities + archived full specs (zero external server).",
                    "profile": profile,
                    "total_opportunities_evaluated": res["total_opportunities_evaluated"],
                    "matches": res["matches"],
                })
            except Exception as exc:
                self._send_json({"detail": str(exc)}, status=400)
            return

        parsed = self._parse_multipart_file(str(self.headers.get("Content-Type") or ""), body)
        if not parsed:
            self._send_json({"detail": "Expected multipart/form-data upload with 'file' field."}, status=400)
            return

        fname, blob = parsed
        try:
            bank, pii_audit = cv_matcher.import_cv_bytes(fname, blob)
            profile = cv_matcher.build_semantic_profile(bank)
            out: dict[str, Any] = {
                "ai_disclosure": "In-Process Local Matcher: PII stripped locally, saved privately to %APPDATA% CV Evidence Bank & matched against full archived specs.",
                "pii_audit": pii_audit,
                "profile": profile,
            }
            if path == "/api/v1/cv/match":
                res = cv_matcher.match_profile_against_opportunities(
                    profile,
                    opps_path=opps_p,
                    archive_db_path=arch_p,
                    role_track=role_track,
                    work_mode=work_mode,
                    top_k=top_k,
                )
                out["total_opportunities_evaluated"] = res["total_opportunities_evaluated"]
                out["matches"] = res["matches"]
            if self._on_cv_updated is not None:
                try:
                    self._on_cv_updated()
                except Exception:
                    pass
            self._send_json(out)
        except Exception as exc:
            self._send_json({"detail": str(exc)}, status=400)


class ReusableThreadingTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def start_local_server(frontend_dir: Path, data_dir: Path) -> tuple[ReusableThreadingTCPServer, str, int]:
    handler = functools.partial(DualRootHTTPHandler, frontend_dir=frontend_dir, data_dir=data_dir)
    try:
        httpd = ReusableThreadingTCPServer(("127.0.0.1", DEFAULT_LOCAL_PORT), handler)
    except OSError:
        httpd = ReusableThreadingTCPServer(("127.0.0.1", 0), handler)

    port = int(httpd.server_address[1])
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, f"http://127.0.0.1:{port}/{HTML_FILENAME}", port


def fetch_json_url(url: str, timeout: int = 18) -> Any | None:
    sep = "&" if "?" in url else "?"
    target = f"{url}{sep}t={int(time.time() * 1000)}"
    req = urllib.request.Request(target, headers={"User-Agent": "GlobalScoutingRadarDesktop/3.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def get_primary_screen_size() -> tuple[int, int]:
    try:
        if webview.screens:
            s = webview.screens[0]
            return int(s.width), int(s.height)
    except Exception:
        pass
    return 1920, 1080


def compute_widget_position(width: int, height: int) -> tuple[int, int]:
    sw, sh = get_primary_screen_size()
    x = max(16, int(sw - width - 24))
    y = max(16, int(sh - height - 64))
    return x, y


def compute_anchored_resize(
    cur_x: int,
    cur_y: int,
    cur_w: int,
    cur_h: int,
    new_w: int,
    new_h: int,
    screen_w: int,
    screen_h: int,
) -> tuple[int, int]:
    right = cur_x + cur_w
    bottom = cur_y + cur_h
    new_x = max(12, min(right - new_w, max(12, screen_w - new_w - 12)))
    new_y = max(12, min(bottom - new_h, max(12, screen_h - new_h - 48)))
    return int(new_x), int(new_y)


class ScoutingRadarController:
    def __init__(self, base_url: str, local_port: int | None, config: dict[str, Any], data_dir: Path | None = None) -> None:
        self.base_url = base_url
        self.local_port = local_port
        self.config = config
        self.data_dir = data_dir
        self.state = load_json(STATE_PATH, {"seen_ids": [], "dismissed_ids": [], "gates": {}})
        self.seen_ids: set[str] = set(self.state.get("seen_ids", []))
        self.outreach_alert_state: dict[str, Any] = dict(self.state.get("outreach_alerts") or {})
        self.splash_window: webview.Window | None = None
        self._splash_started_at: float = 0.0
        self._splash_closed = threading.Event()
        self._widget_loaded = threading.Event()
        self.outreach_due_summary: dict[str, int] = {"overdue": 0, "due_today": 0, "total_due": 0, "total_contacts": 0}
        self.dismissed_ids: set[str] = set(self.state.get("dismissed_ids", []))
        self.synced_gates: dict[str, Any] = dict(self.state.get("gates", {}) or {})

        self.widget_window: webview.Window | None = None
        self.full_window: webview.Window | None = None
        self.tray_icon: pystray.Icon | None = None

        self.widget_visible: bool = True
        self.widget_expanded: bool = bool(config.get("widget_start_expanded", False))
        self.full_visible: bool = False
        self.is_quitting: bool = False
        self.stop_event = threading.Event()
        self.check_now_event = threading.Event()
        self._lock = threading.Lock()

        self.health_pct: float | None = None
        self.health_label: str = "Health: syncing..."
        self.total_roles_count: int = 0
        self.direct_roles_count: int = 0
        self.triage_count: int = 0
        self.last_sync_utc: str = ""
        self._last_health_alert_below: bool = False

    def _save_state(self) -> None:
        save_json(
            STATE_PATH,
            {
                "seen_ids": sorted(self.seen_ids),
                "dismissed_ids": sorted(self.dismissed_ids),
                "gates": self.synced_gates,
                "outreach_alerts": self.outreach_alert_state,
            },
        )

    def _status_color(self) -> str:
        if self.health_pct is None:
            return "#7C3AED"
        if self.health_pct >= 90.0:
            return "#10b981"
        if self.health_pct >= 80.0:
            return "#f59e0b"
        return "#ef4444"

    def get_widget_status(self) -> dict[str, Any]:
        return {
            "health_pct": self.health_pct,
            "health_color": self._status_color(),
            "health_label": self.health_label,
            "total_roles": self.total_roles_count,
            "direct_roles": self.direct_roles_count,
            "triage_count": self.triage_count,
            "feed_url": resolve_feed_url(self.config),
            "coverage_url": resolve_coverage_url(self.config),
            "widget_on_top": bool(self.config.get("widget_on_top", True)),
            "mute_sound": bool(self.config.get("mute_sound", False)),
            "alert_filter": str(self.config.get("alert_filter", "all")),
            "widget_expanded": self.widget_expanded,
            "widget_start_expanded": bool(self.config.get("widget_start_expanded", False)),
            "last_sync_utc": self.last_sync_utc,
            "cv_status": cv_matcher.get_cv_status() if cv_matcher else {"loaded": False},
        }

    def _update_tray_visuals(self) -> None:
        if not self.tray_icon:
            return
        try:
            self.tray_icon.icon = make_radar_icon(self._status_color(), save_png=False)
            pct_str = f"{self.health_pct:.1f}%" if self.health_pct is not None else "syncing"
            roles_str = f"{self.total_roles_count} roles" if self.total_roles_count else "syncing"
            self.tray_icon.title = f"{APP_NAME} - {pct_str} - {roles_str}"
            self.tray_icon.update_menu()
        except Exception:
            pass

    def set_widget_expanded(self, expanded: bool) -> dict[str, Any]:
        win = self.widget_window
        target = bool(expanded)
        self.widget_expanded = target
        if win is not None:
            new_w, new_h = (
                (WIDGET_EXPANDED_W, WIDGET_EXPANDED_H)
                if target
                else (WIDGET_COLLAPSED_W, WIDGET_COLLAPSED_H)
            )
            sw, sh = get_primary_screen_size()
            try:
                cur_x = int(getattr(win, "x", 0) or 0)
                cur_y = int(getattr(win, "y", 0) or 0)
                cur_w = int(getattr(win, "width", new_w) or new_w)
                cur_h = int(getattr(win, "height", new_h) or new_h)
                if cur_w <= 0 or cur_h <= 0:
                    nx, ny = compute_widget_position(new_w, new_h)
                else:
                    nx, ny = compute_anchored_resize(cur_x, cur_y, cur_w, cur_h, new_w, new_h, sw, sh)
                do_anim = self._should_animate_widget_toggle()
                hwnd = self._get_window_hwnd(win)
                start_box = (cur_x, cur_y, cur_w, cur_h)
                end_box = (nx, ny, new_w, new_h)
                if do_anim and not target:
                    try:
                        win.evaluate_js("window.dispatchEvent(new CustomEvent('gsr-widget-morph', { detail: { direction: 'collapse' } }));")
                    except Exception:
                        pass
                    import time as _t
                    _t.sleep(0.115)
                elif do_anim and target:
                    try:
                        win.evaluate_js("window.GSRMotion && window.GSRMotion.prepareEntrance && window.GSRMotion.prepareEntrance('widget');")
                    except Exception:
                        pass
                morphed = False
                if do_anim and hwnd and _native_splash is not None:
                    morphed = _native_splash.animate_window_bounds(hwnd, start_box, end_box, duration_ms=130 if target else 110)
                if not morphed:
                    win.resize(new_w, new_h)
                    win.move(nx, ny)
                    self._polish_window_dwm(win)
                if do_anim:
                    ev_dir = "expand" if target else "collapse_settle"
                    try:
                        win.evaluate_js(f"window.dispatchEvent(new CustomEvent('gsr-widget-morph', {{ detail: {{ direction: {json.dumps(ev_dir)} }} }}));")
                    except Exception:
                        pass
            except Exception:
                try:
                    nx, ny = compute_widget_position(new_w, new_h)
                    win.resize(new_w, new_h)
                    win.move(nx, ny)
                except Exception:
                    pass
        if self.tray_icon:
            try:
                self.tray_icon.update_menu()
            except Exception:
                pass
        return {"ok": True, "expanded": self.widget_expanded}

    def toggle_widget_expanded(self, *_: Any) -> None:
        if not self.widget_visible:
            self.toggle_widget()
        self.set_widget_expanded(not self.widget_expanded)
        if self.widget_window:
            try:
                self.widget_window.evaluate_js(
                    f"if (window.GSRWidget && window.GSRWidget.setExpandedUI) window.GSRWidget.setExpandedUI({json.dumps(self.widget_expanded)});"
                )
            except Exception:
                pass

    def show_full_app(self, *_: Any, open_health: bool = False) -> None:
        if not self.full_window:
            return
        was_hidden = not self.full_visible
        if was_hidden:
            try:
                self.full_window.evaluate_js("window.GSRMotion && window.GSRMotion.prepareEntrance && window.GSRMotion.prepareEntrance('map');")
            except Exception:
                pass
        self._polish_window_dwm(self.full_window)
        self.full_window.show()
        saved_b = self.state.get("full_window_bounds")
        if was_hidden and isinstance(saved_b, dict) and saved_b.get("maximized"):
            try:
                self.full_window.maximize()
            except Exception:
                self.full_window.restore()
        else:
            self.full_window.restore()
        self.full_visible = True
        if was_hidden:
            self._fade_in_window(self.full_window, 220)
            try:
                self.full_window.evaluate_js("window.dispatchEvent(new CustomEvent('gsr-play-entrance', { detail: { target: 'map' } }));")
            except Exception:
                pass
        if open_health:
            cov_url = resolve_coverage_url(self.config)
            try:
                self.full_window.evaluate_js(
                    f"if (window.GSRHealth) {{ window.GSR_COVERAGE_URL = {json.dumps(cov_url)}; window.GSRHealth.open('overview'); }}"
                )
            except Exception:
                pass

    def open_role_in_full_app(self, role_id: str, tab: str = "fit") -> dict[str, Any]:
        if not self.full_window:
            return {"ok": False}
        self.show_full_app(open_health=False)
        clean_id = str(role_id or "").strip()
        clean_tab = "live" if str(tab or "").lower() == "live" else "fit"
        if not clean_id:
            return {"ok": True}

        js = (
            "(function(rid, tabName){"
            "  var tries = 0;"
            "  function go(){"
            "    var opps = (window.GSR_STATE && window.GSR_STATE.opportunities) || [];"
            "    var opp = opps.find(function(o){ return String(o && o.id) === String(rid); });"
            "    if (!opp && tries++ < 15) { setTimeout(go, 250); return; }"
            "    if (!opp) return;"
            "    if (window.GSR_MAP && Number.isFinite(Number(opp.lat))) {"
            "      var lon = Number(opp.lon != null ? opp.lon : opp.lng);"
            "      if (Number.isFinite(lon)) {"
            "        try { window.GSR_MAP.setView([Number(opp.lat), lon], Math.max(window.GSR_MAP.getZoom(), 8), { animate: true }); } catch(e) {}"
            "      }"
            "    }"
            "    if (window.GSRInspector && typeof window.GSRInspector.open === 'function') {"
            "      window.GSRInspector.open(opp);"
            "      if (tabName === 'live') {"
            "        setTimeout(function(){ var b = document.getElementById('gsrRiTabLive'); if (b) b.click(); }, 70);"
            "      } else {"
            "        setTimeout(function(){ var b = document.getElementById('gsrRiTabFit'); if (b) b.click(); }, 70);"
            "      }"
            "    }"
            "  }"
            "  go();"
            f"}})({json.dumps(clean_id)}, {json.dumps(clean_tab)});"
        )
        try:
            self.full_window.evaluate_js(js)
        except Exception:
            pass
        return {"ok": True, "role_id": clean_id, "tab": clean_tab}

    def show_health_tab(self, *_: Any) -> None:
        self.show_full_app(open_health=True)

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
        if self.tray_icon:
            try:
                self.tray_icon.update_menu()
            except Exception:
                pass

    def toggle_widget_on_top(self, *_: Any) -> bool:
        new_state = not bool(self.config.get("widget_on_top", True))
        self.config["widget_on_top"] = new_state
        save_json(CONFIG_PATH, self.config)
        if self.widget_window:
            self.widget_window.on_top = new_state
        if self.tray_icon:
            try:
                self.tray_icon.update_menu()
            except Exception:
                pass
        self._push_status_to_widget()
        return new_state

    def toggle_mute_sound(self, *_: Any) -> bool:
        new_state = not bool(self.config.get("mute_sound", False))
        self.config["mute_sound"] = new_state
        save_json(CONFIG_PATH, self.config)
        self._push_status_to_widget()
        return new_state

    def set_start_expanded(self, val: bool) -> bool:
        new_state = bool(val)
        self.config["widget_start_expanded"] = new_state
        save_json(CONFIG_PATH, self.config)
        self._push_status_to_widget()
        return new_state

    def set_alert_filter(self, mode: str) -> None:
        self.config["alert_filter"] = mode
        save_json(CONFIG_PATH, self.config)
        if self.tray_icon:
            try:
                self.tray_icon.update_menu()
            except Exception:
                pass
        self._push_status_to_widget()

    def sync_widget_filters(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return {"ok": False}
        with self._lock:
            if isinstance(payload.get("dismissed_ids"), list):
                self.dismissed_ids = {str(x) for x in payload["dismissed_ids"] if x}
            if isinstance(payload.get("gates"), dict):
                self.synced_gates = dict(payload["gates"])
            self._save_state()
        return {"ok": True, "dismissed_count": len(self.dismissed_ids)}

    def get_user_store(self) -> dict[str, Any]:
        with self._lock:
            doc = load_user_store_file()
        return {"ok": True, **doc}

    def patch_user_store(
        self,
        patch: Any = None,
        delete_keys: Any = None,
        source: str = "main",
    ) -> dict[str, Any]:
        src = str(source or "main").strip().lower()
        with self._lock:
            doc, applied, deleted = patch_user_store_file(patch, delete_keys)
        if applied or deleted:
            if "gsr_app_crm_v1" in applied and isinstance(applied["gsr_app_crm_v1"], dict):
                out_list = applied["gsr_app_crm_v1"].get("outreach")
                if isinstance(out_list, list):
                    try:
                        self.sync_outreach_schedule(out_list)
                    except Exception:
                        pass
            if "gsr_display_prefs_v1" in applied and isinstance(applied["gsr_display_prefs_v1"], dict):
                try:
                    save_ui_prefs_file(applied["gsr_display_prefs_v1"])
                except Exception:
                    pass
            target = self.full_window if src == "widget" else self.widget_window
            if target is not None:
                detail = json.dumps({"source": src, "patch": applied, "deleted": deleted, "version": doc.get("version", 0)})
                js = f"window.dispatchEvent(new CustomEvent('gsr-store-external-update', {{ detail: {detail} }}));"
                try:
                    target.evaluate_js(js)
                except Exception:
                    pass
        return {"ok": True, "applied": list(applied.keys()), "deleted": deleted, **doc}

    def seed_user_store(self, seed_map: Any = None, source: str = "main") -> dict[str, Any]:
        src = str(source or "main").strip().lower()
        with self._lock:
            doc, added = seed_user_store_file(seed_map)
        if added:
            if "gsr_app_crm_v1" in added and isinstance(added["gsr_app_crm_v1"], dict):
                out_list = added["gsr_app_crm_v1"].get("outreach")
                if isinstance(out_list, list):
                    try:
                        self.sync_outreach_schedule(out_list)
                    except Exception:
                        pass
            target = self.full_window if src == "widget" else self.widget_window
            if target is not None:
                detail = json.dumps({"source": src, "patch": added, "deleted": [], "version": doc.get("version", 0)})
                js = f"window.dispatchEvent(new CustomEvent('gsr-store-external-update', {{ detail: {detail} }}));"
                try:
                    target.evaluate_js(js)
                except Exception:
                    pass
        return {"ok": True, "added": list(added.keys()), **doc}

    def sync_outreach_schedule(self, items: Any) -> dict[str, Any]:
        try:
            saved = save_outreach_sync_file(items)
            summary = self.check_outreach_alerts(force_digest=False, items_override=saved)
            return {"ok": True, "summary": summary}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def check_outreach_alerts(
        self,
        force_digest: bool = False,
        items_override: list[dict[str, Any]] | None = None,
    ) -> dict[str, int]:
        items = items_override if items_override is not None else load_outreach_sync_file()
        alerts_enabled = bool(self.config.get("notify_outreach_due", True))
        digest_hour = int(self.config.get("outreach_digest_hour", 9) or 9)
        with self._lock:
            toasts, next_state, summary = evaluate_outreach_alerts(
                items,
                alert_state=self.outreach_alert_state,
                digest_hour=digest_hour,
                force_digest=force_digest,
                alerts_enabled=alerts_enabled,
            )
            self.outreach_due_summary = summary
            if next_state != self.outreach_alert_state:
                self.outreach_alert_state = next_state
                self._save_state()
        for t in toasts:
            self.send_toast(t["title"], t["message"])
        if self.tray_icon:
            try:
                self.tray_icon.update_menu()
            except Exception:
                pass
        return summary

    def toggle_outreach_alerts(self, *_: Any) -> bool:
        nxt = not bool(self.config.get("notify_outreach_due", True))
        self.config["notify_outreach_due"] = nxt
        save_json(CONFIG_PATH, self.config)
        if self.tray_icon:
            try:
                self.tray_icon.update_menu()
            except Exception:
                pass
        return nxt

    def open_outreach_from_tray(self, *_: Any) -> None:
        self.show_full_app(open_health=False)
        if self.full_window is not None:
            filt = "due" if self.outreach_due_summary.get("total_due", 0) > 0 else "all"
            detail = json.dumps({"roleId": "", "filter": filt})
            js = f"setTimeout(function(){{ window.dispatchEvent(new CustomEvent('gsr-open-outreach-crm', {{ detail: {detail} }})); }}, 140);"
            try:
                self.full_window.evaluate_js(js)
            except Exception:
                pass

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
        self.save_full_window_bounds()
        if self.is_quitting:
            return True
        if self.full_window:
            self.full_window.hide()
            self.full_visible = False
        return False

    def _push_status_to_widget(self) -> None:
        if self.widget_window is None:
            return
        try:
            self.widget_window.evaluate_js(
                f"if (window.GSRWidget && window.GSRWidget.onDesktopSync) window.GSRWidget.onDesktopSync({json.dumps(self.get_widget_status())});"
            )
        except Exception:
            pass

    def sync_window_on_load(self, win: webview.Window | None, is_widget: bool = False) -> None:
        if win is None:
            return
        feed_url = resolve_feed_url(self.config)
        cov_url = resolve_coverage_url(self.config)
        if is_widget:
            js = (
                f"window.GSR_FEED_URL = {json.dumps(feed_url)};"
                f"window.GSR_COVERAGE_URL = {json.dumps(cov_url)};"
                f"if (window.GSRWidget && window.GSRWidget.onDesktopSync) window.GSRWidget.onDesktopSync({json.dumps(self.get_widget_status())});"
            )
        else:
            js = (
                "try { if (navigator.serviceWorker) navigator.serviceWorker.getRegistrations().then(rs => rs.forEach(r => r.unregister())); if (window.caches) caches.keys().then(ks => ks.forEach(k => caches.delete(k))); } catch(e) {}"
                f"window.GSR_FEED_URL = {json.dumps(feed_url)};"
                f"window.GSR_COVERAGE_URL = {json.dumps(cov_url)};"
                f"window.GSR_PPP_URL = \"/data/regional_purchasing_power.geojson\";"
                f"try {{ if (!localStorage.getItem('gsr_feed_url')) localStorage.setItem('gsr_feed_url', {json.dumps(feed_url)}); }} catch(e) {{}}"
                f"if (window.refreshOpportunities) window.refreshOpportunities({json.dumps(feed_url)});"
                f"if (window.GSRHealth) window.GSRHealth.setCoverageUrl({json.dumps(cov_url)});"
            )
            if self.local_port:
                _local_api = f"http://127.0.0.1:{self.local_port}"
                js += (
                    f"try {{ var _curApi = localStorage.getItem('gsr_api_url') || ''; "
                    f"if (!_curApi || _curApi.includes(':8000') || _curApi.includes(':8088')) localStorage.setItem('gsr_api_url', {json.dumps(_local_api)}); "
                    f"var _inp = document.getElementById('apiUrlInput'); "
                    f"if (_inp && (!_inp.value || _inp.value.includes(':8000') || _inp.value.includes(':8088'))) _inp.value = {json.dumps(_local_api)}; "
                    f"var _hb = document.getElementById('checkHealthBtn'); if (_hb) _hb.click(); }} catch(e) {{}}"
                )
        try:
            win.evaluate_js(js)
        except Exception:
            pass

    def push_refresh_to_views(self, feed_url: str | None = None, cov_url: str | None = None) -> None:
        f_url = feed_url or resolve_feed_url(self.config)
        c_url = cov_url or resolve_coverage_url(self.config)
        if self.full_window is not None:
            js = (
                f"window.GSR_FEED_URL = {json.dumps(f_url)};"
                f"window.GSR_COVERAGE_URL = {json.dumps(c_url)};"
                f"window.GSR_PPP_URL = \"/data/regional_purchasing_power.geojson\";"
                f"if (window.refreshOpportunities) window.refreshOpportunities({json.dumps(f_url)});"
                f"if (window.GSRHealth) window.GSRHealth.setCoverageUrl({json.dumps(c_url)});"
            )
            try:
                self.full_window.evaluate_js(js)
            except Exception:
                pass
        if self.widget_window is not None:
            try:
                self.widget_window.evaluate_js(
                    f"if (window.GSRWidget && window.GSRWidget.onDesktopSync) window.GSRWidget.onDesktopSync({json.dumps(self.get_widget_status())}, true);"
                )
            except Exception:
                pass

    def send_toast(
        self,
        title: str,
        message: str,
        action_label: str | None = None,
        action_url: str | None = None,
    ) -> None:
        if Notification is not None:
            try:
                toast = Notification(
                    app_id=APP_NAME,
                    title=title,
                    msg=message,
                    duration="short",
                    icon=str(ICON_PATH.resolve()),
                )
                if not self.config.get("mute_sound", False) and audio is not None:
                    toast.set_audio(audio.Default, loop=False)
                if action_label and action_url and action_url.startswith(("http://", "https://")):
                    toast.add_actions(label=action_label, launch=action_url)
                toast.show()
                return
            except Exception as exc:
                print(f"[Toast Error] {exc}", file=sys.stderr)

        if sys.platform == "win32":
            safe_t = title.replace("'", "''")
            safe_m = message.replace("'", "''")
            ps = (
                "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null;"
                "$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
                f"$t.GetElementsByTagName('text')[0].AppendChild($t.CreateTextNode('{safe_t}')) | Out-Null;"
                f"$t.GetElementsByTagName('text')[1].AppendChild($t.CreateTextNode('{safe_m}')) | Out-Null;"
                "$n = [Windows.UI.Notifications.ToastNotification]::new($t);"
                f"[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{APP_NAME}').Show($n);"
            )
            try:
                subprocess.Popen(
                    ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                pass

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
        item_id = str(item.get("id") or f"{item.get('org', '')}-{item.get('title', '')}")
        if item_id in self.dismissed_ids:
            return False

        mode = self.config.get("alert_filter", "all")
        track = str(
            item.get("roleTrack")
            or item.get("role_track")
            or item.get("compensation")
            or item.get("type")
            or ""
        ).lower()
        if mode != "all" and mode not in track:
            return False

        paid_gate = str((self.synced_gates or {}).get("paidGate") or "all").lower()
        if paid_gate == "paid" and ("volunteer" in track or "unpaid" in track or "intern" in track):
            return False

        return True

    def _poll_coverage_health(self, cov_url: str) -> None:
        cov_data = fetch_json_url(cov_url)
        if not isinstance(cov_data, dict) and self.local_port:
            cov_data = fetch_json_url(f"http://127.0.0.1:{self.local_port}/data/coverage_summary.json")

        if isinstance(cov_data, dict) and isinstance(cov_data.get("headline"), dict):
            hl = cov_data["headline"]
            mapped_pct = float(hl.get("verified_working_pct_mapped", hl.get("verified_working_pct_all", 0.0)))
            verified = int(hl.get("verified_working", 0))
            mapped = int(hl.get("mapped_clubs", hl.get("total_clubs", 0)))
            self.health_pct = mapped_pct
            self.triage_count = int(hl.get("fail_blocked_http", 0)) + int(hl.get("warn_silent_empty", 0))
            roles_txt = (
                f"{self.total_roles_count} roles ({self.direct_roles_count} live)"
                if self.total_roles_count
                else f"{int(hl.get('total_roles_found', 0))} live roles"
            )
            self.health_label = f"Health: {mapped_pct:.1f}% ({verified}/{mapped}) | {roles_txt} | {self.triage_count} triage"

            min_pct = float(self.config.get("min_health_alert_pct", 85.0))
            if self.config.get("notify_health_drop", True) and mapped_pct < min_pct:
                if not self._last_health_alert_below:
                    self.send_toast(
                        f"Scouting Feed Health Dropped ({mapped_pct:.1f}%)",
                        f"{self.triage_count} clubs need triage. Open Coverage & Health to inspect.",
                        action_label="Open Actions",
                        action_url=DEFAULT_ACTIONS_URL,
                    )
                    self._last_health_alert_below = True
            else:
                self._last_health_alert_below = False

    def check_feed_once(self, manual: bool = False) -> None:
        feed_url = resolve_feed_url(self.config)
        cov_url = resolve_coverage_url(self.config)

        payload = fetch_json_url(feed_url)
        used_url = feed_url
        if payload is None and self.local_port:
            local_feed = f"http://127.0.0.1:{self.local_port}/data/opportunities.json"
            payload = fetch_json_url(local_feed)
            if payload is not None:
                used_url = local_feed

        items = self._extract_items(payload) if payload is not None else []
        if items:
            self.total_roles_count = len(items)
            self.direct_roles_count = sum(1 for i in items if i.get("source_type") == "direct_club_scrape")
            self.last_sync_utc = datetime.now(timezone.utc).strftime("%H:%M UTC")

        self._poll_coverage_health(cov_url)
        self._update_tray_visuals()

        if not items:
            if manual:
                self.send_toast("Feed Sync Failed", f"Could not reach live feed:\n{feed_url}")
            self._push_status_to_widget()
            return

        with self._lock:
            current_ids = {
                str(i.get("id") or f"{i.get('org', '')}-{i.get('title', '')}")
                for i in items
            }

            if not self.seen_ids:
                self.seen_ids = current_ids
                self._save_state()
                self.push_refresh_to_views(used_url, cov_url)
                if manual:
                    pct_txt = f" | Health {self.health_pct:.1f}%" if self.health_pct is not None else ""
                    self.send_toast(
                        "Feed Connected",
                        f"Synced {len(items)} roles ({self.direct_roles_count} direct){pct_txt}.",
                    )
                return

            new_items = [
                i
                for i in items
                if str(i.get("id") or f"{i.get('org', '')}-{i.get('title', '')}") not in self.seen_ids
            ]

            if new_items:
                self.seen_ids.update(current_ids)
                self._save_state()
                self.push_refresh_to_views(used_url, cov_url)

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
                            f"{org} - {loc}",
                            action_label="Open Listing" if url else None,
                            action_url=url or None,
                        )
                else:
                    self.send_toast(
                        f"{len(alertable)} New Scouting Opportunities",
                        "Multiple new roles matched your radar filter. Open the widget or map to review.",
                    )
            else:
                self.push_refresh_to_views(used_url, cov_url)
                if manual:
                    pct_txt = f"Health {self.health_pct:.1f}% - " if self.health_pct is not None else ""
                    self.send_toast(
                        "Radar Up to Date",
                        f"{pct_txt}{len(items)} roles ({self.direct_roles_count} direct) -- no new openings yet.",
                    )

    def poll_loop(self) -> None:
        if self.stop_event.wait(2.0):
            return
        self.check_feed_once(manual=False)
        self.check_outreach_alerts(force_digest=False)

        while not self.stop_event.is_set():
            interval_sec = max(60, int(self.config.get("poll_interval_minutes", 30)) * 60)
            triggered = self.check_now_event.wait(timeout=interval_sec)
            if self.stop_event.is_set():
                break
            if triggered:
                self.check_now_event.clear()
                self.check_feed_once(manual=True)
                self.check_outreach_alerts(force_digest=False)
            else:
                self.check_feed_once(manual=False)
                self.check_outreach_alerts(force_digest=False)

    def _get_window_hwnd(self, win: Any) -> int:
        if win is None or sys.platform != "win32":
            return 0
        try:
            native = getattr(win, "native", None)
            if native is not None and hasattr(native, "Handle"):
                return int(native.Handle.ToInt64())
        except Exception:
            pass
        try:
            title = str(getattr(win, "title", "") or "")
            if title and _native_splash is not None and hasattr(_native_splash, "find_window_by_title"):
                return int(_native_splash.find_window_by_title(title) or 0)
        except Exception:
            pass
        return 0

    def _polish_window_dwm(self, win: Any) -> None:
        if _native_splash is None or win is None:
            return
        hwnd = self._get_window_hwnd(win)
        if hwnd:
            _native_splash.apply_dwm_rounded_corners(hwnd)

    def _fade_in_window(self, win: Any, duration_ms: int = 240) -> None:
        if _native_splash is None or win is None:
            return
        hwnd = self._get_window_hwnd(win)
        if hwnd:
            _native_splash.apply_dwm_rounded_corners(hwnd)
            threading.Thread(
                target=_native_splash.fade_in_window_hwnd,
                args=(hwnd, duration_ms),
                daemon=True,
            ).start()

    def on_full_loaded(self) -> None:
        if self.full_window is not None:
            self._polish_window_dwm(self.full_window)
            self.sync_window_on_load(self.full_window, is_widget=False)

    def save_full_window_bounds(self) -> dict[str, Any] | None:
        win = self.full_window
        if win is None:
            return None
        rect = None
        if _native_splash is not None:
            hwnd = self._get_window_hwnd(win)
            if hwnd:
                rect = _native_splash.get_window_rect_state(hwnd)
        if rect is None:
            try:
                w = int(getattr(win, "width", 0) or 0)
                h = int(getattr(win, "height", 0) or 0)
                if w >= 300 and h >= 300:
                    rect = {
                        "x": int(getattr(win, "x", 0) or 0),
                        "y": int(getattr(win, "y", 0) or 0),
                        "width": w,
                        "height": h,
                        "maximized": False,
                    }
            except Exception:
                pass
        if rect is not None:
            self.state["full_window_bounds"] = rect
            try:
                save_json(STATE_PATH, self.state)
            except Exception:
                pass
        return rect

    def _should_animate_widget_toggle(self) -> bool:
        try:
            ui_p = load_ui_prefs_file()
            if ui_p.get("reduced_effects"):
                return False
            st_doc = load_user_store_file()
            mo = (st_doc.get("data") or {}).get("gsr_motion_prefs_v1")
            if isinstance(mo, dict):
                if mo.get("apply_widget_toggle") is False:
                    return False
                if str(mo.get("entrance_style") or "").strip().lower() == "instant":
                    return False
        except Exception:
            pass
        return True

    def minimize_full_window(self) -> dict[str, Any]:
        if self.full_window is not None:
            try:
                self.full_window.minimize()
            except Exception:
                pass
        return {"ok": True}

    def toggle_maximize_full_window(self) -> dict[str, Any]:
        if self.full_window is not None:
            try:
                native = getattr(self.full_window, "native", None)
                if native is not None and hasattr(native, "WindowState"):
                    import System.Windows.Forms as _WinForms
                    if native.WindowState == _WinForms.FormWindowState.Maximized:
                        self.full_window.restore()
                    else:
                        self.full_window.maximize()
                    return {"ok": True}
            except Exception:
                pass
            try:
                self.full_window.toggle_fullscreen()
            except Exception:
                pass
        return {"ok": True}

    def start_full_window_resize(self, edge: str = "se") -> dict[str, Any]:
        if _native_splash is None or self.full_window is None:
            return {"ok": False}
        hwnd = self._get_window_hwnd(self.full_window)
        if not hwnd:
            return {"ok": False}
        threading.Thread(
            target=_native_splash.start_frameless_resize_loop,
            kwargs={"hwnd": hwnd, "edge": str(edge or "se"), "min_w": 960, "min_h": 620, "on_done": self.save_full_window_bounds},
            daemon=True,
        ).start()
        return {"ok": True}

    def start_full_window_drag(self) -> dict[str, Any]:
        if _native_splash is None or self.full_window is None:
            return {"ok": False}
        hwnd = self._get_window_hwnd(self.full_window)
        if not hwnd:
            return {"ok": False}
        _native_splash.start_frameless_drag(hwnd)
        threading.Thread(target=_native_splash.watch_drag_release, args=(self.save_full_window_bounds,), daemon=True).start()
        return {"ok": True}

    def close_full_window(self) -> dict[str, Any]:
        if self.full_window is not None:
            self.save_full_window_bounds()
            try:
                self.full_window.hide()
                self.full_visible = False
            except Exception:
                pass
        return {"ok": True}

    def preview_boot_splash(self, style: str = "radar_discovery") -> dict[str, Any]:
        if _native_splash is None or sys.platform != "win32":
            return {"ok": False}
        ui_prefs = load_ui_prefs_file()
        is_light = str(ui_prefs.get("skin") or "").strip().lower() in _native_splash.LIGHT_SKINS
        threading.Thread(
            target=_native_splash.run_native_layered_splash,
            kwargs={
                "size": 440,
                "min_ms": 3350,
                "max_ms": 4000,
                "is_light": is_light,
                "style": str(style or "radar_discovery"),
                "stop_event": self.stop_event,
            },
            daemon=True,
        ).start()
        return {"ok": True}

    def on_widget_loaded(self) -> None:
        self._widget_loaded.set()
        if self.widget_window is not None:
            self._polish_window_dwm(self.widget_window)
            self.sync_window_on_load(self.widget_window, is_widget=True)

    def dismiss_splash(self, reveal_widget: bool = True) -> None:
        if self._splash_closed.is_set():
            return
        self._splash_closed.set()
        sw = self.splash_window
        if sw is not None:
            try:
                sw.evaluate_js("window.GSRSplash && window.GSRSplash.fadeOut && window.GSRSplash.fadeOut();")
            except Exception:
                pass
            import time as _time
            _time.sleep(0.18)
        if reveal_widget and not self.is_quitting and self.widget_window is not None:
            try:
                self.widget_window.evaluate_js("window.GSRMotion && window.GSRMotion.prepareEntrance && window.GSRMotion.prepareEntrance('widget');")
            except Exception:
                pass
            try:
                self._polish_window_dwm(self.widget_window)
                self.widget_window.show()
                self.widget_visible = True
                self._fade_in_window(self.widget_window, 260)
                self.widget_window.evaluate_js("window.dispatchEvent(new CustomEvent('gsr-play-entrance', { detail: { target: 'widget' } }));")
            except Exception:
                pass
        if sw is not None:
            self.splash_window = None
            try:
                sw.destroy()
            except Exception:
                pass

    def coordinate_boot_splash(self, min_ms: int = 1200, max_ms: int = 4500) -> None:
        import time as _time

        start = self._splash_started_at or _time.monotonic()
        while not self.is_quitting and not self._splash_closed.is_set():
            elapsed_ms = (_time.monotonic() - start) * 1000.0
            plan = compute_splash_timing(
                elapsed_ms,
                min_ms=min_ms,
                max_ms=max_ms,
                widget_ready=self._widget_loaded.is_set(),
            )
            if plan["ready_to_close"]:
                break
            self._widget_loaded.wait(timeout=min(0.12, max(0.03, plan["remaining_ms"] / 1000.0)))
        self.dismiss_splash(reveal_widget=not self.is_quitting)

    def preview_motion_entrance(self, style_id: str = "") -> dict[str, Any]:
        sid = str(style_id or "").strip().lower()
        if self.widget_window is not None and self.widget_visible:
            payload = json.dumps({"target": "widget", "force": True, "styleId": sid or None})
            try:
                self.widget_window.evaluate_js(f"window.dispatchEvent(new CustomEvent('gsr-play-entrance', {{ detail: {payload} }}));")
            except Exception:
                pass
        return {"ok": True}

    def quit_app(self, *_: Any) -> None:
        self.save_full_window_bounds()
        self.is_quitting = True
        self._splash_closed.set()
        self._widget_loaded.set()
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
        self._ctrl.show_full_app(open_health=False)
        return {"ok": True}

    def open_role_in_full_app(self, role_id: str, tab: str = "fit") -> dict[str, Any]:
        return self._ctrl.open_role_in_full_app(role_id, tab)

    def open_health_tab(self) -> dict[str, bool]:
        self._ctrl.show_full_app(open_health=True)
        return {"ok": True}

    def set_widget_expanded(self, expanded: bool) -> dict[str, Any]:
        return self._ctrl.set_widget_expanded(bool(expanded))

    def get_widget_status(self) -> dict[str, Any]:
        return self._ctrl.get_widget_status()

    def toggle_on_top(self) -> dict[str, Any]:
        return {"ok": True, "widget_on_top": self._ctrl.toggle_widget_on_top()}

    def toggle_mute(self) -> dict[str, Any]:
        return {"ok": True, "mute_sound": self._ctrl.toggle_mute_sound()}

    def set_start_expanded(self, val: bool) -> dict[str, Any]:
        return {"ok": True, "widget_start_expanded": self._ctrl.set_start_expanded(bool(val))}

    def sync_widget_filters(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._ctrl.sync_widget_filters(payload)

    def open_external_url(self, url: str) -> dict[str, bool]:
        u = str(url or "").strip()
        if u.startswith(("http://", "https://")):
            webbrowser.open(u)
            return {"ok": True}
        return {"ok": False}

    def hide_widget(self) -> dict[str, bool]:
        if self._ctrl.widget_window:
            self._ctrl.widget_window.hide()
            self._ctrl.widget_visible = False
        return {"ok": True}

    def set_feed_url(self, url: str) -> dict[str, Any]:
        cleaned = (url or "").strip() or DEFAULT_FEED_URL
        self._ctrl.config["feed_url"] = cleaned
        save_json(CONFIG_PATH, self._ctrl.config)
        self._ctrl.trigger_manual_check()
        return {"ok": True, "feed_url": cleaned}

    def check_now(self) -> dict[str, bool]:
        self._ctrl.trigger_manual_check()
        return {"ok": True}

    def _resolve_runtime_data_dir(self) -> Path:
        if self._ctrl.data_dir and Path(self._ctrl.data_dir).exists():
            return Path(self._ctrl.data_dir)
        _, d = get_project_dirs()
        return d

    def get_cv_status(self) -> dict[str, Any]:
        if cv_matcher is None:
            return {"loaded": False, "error": "cv_matcher unavailable"}
        return cv_matcher.get_cv_status()

    def upload_cv_dialog(self) -> dict[str, Any]:
        if cv_matcher is None:
            return {"ok": False, "error": "cv_matcher unavailable"}
        win = self._ctrl.full_window if self._ctrl.full_visible else (self._ctrl.widget_window or self._ctrl.full_window)
        if win is None:
            return {"ok": False, "error": "No active window"}

        dialog_type = getattr(getattr(webview, "FileDialog", None), "OPEN", None)
        if dialog_type is None:
            dialog_type = getattr(webview, "OPEN_DIALOG", 10)

        default_dir = str(Path.home() / "Documents")
        if not Path(default_dir).exists():
            default_dir = str(Path.home())

        try:
            chosen = win.create_file_dialog(
                dialog_type,
                directory=default_dir,
                allow_multiple=False,
                file_types=(
                    "CV Files (*.pdf;*.docx;*.md;*.txt)",
                    "PDF Files (*.pdf)",
                    "Word Documents (*.docx)",
                    "Markdown Files (*.md;*.txt)",
                    "All files (*.*)",
                ),
            )
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

        if not chosen:
            return {"ok": False, "cancelled": True}

        src = Path(chosen[0] if isinstance(chosen, (list, tuple)) else str(chosen))
        try:
            status = cv_matcher.import_cv_file(src)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

        self._ctrl._push_status_to_widget()
        if self._ctrl.full_window is not None:
            try:
                self._ctrl.full_window.evaluate_js(
                    f"window.dispatchEvent(new CustomEvent('gsr-cv-updated', {{ detail: {json.dumps(status)} }}));"
                )
            except Exception:
                pass
        return {"ok": True, "status": status}

    def clear_cv(self) -> dict[str, Any]:
        if cv_matcher is None:
            return {"ok": False}
        status = cv_matcher.clear_cv_bank()
        self._ctrl._push_status_to_widget()
        if self._ctrl.full_window is not None:
            try:
                self._ctrl.full_window.evaluate_js(
                    f"window.dispatchEvent(new CustomEvent('gsr-cv-updated', {{ detail: {json.dumps(status)} }}));"
                )
            except Exception:
                pass
        return {"ok": True, "status": status}

    def get_spec_diff_history(self, opp: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(opp, dict):
            return {"ok": False, "diffs": []}
        d_dir = self._resolve_runtime_data_dir()
        archive_db = d_dir / "cache" / "jd_archive.db"
        if not archive_db.exists():
            alt = Path.cwd() / "data" / "cache" / "jd_archive.db"
            if alt.exists():
                archive_db = alt
        if not archive_db.exists():
            return {"ok": True, "diffs": [], "snapshot_count": 0}

        import sqlite3 as _sq
        rid = str(opp.get("id") or "").strip()
        url = str(opp.get("url") or opp.get("applyUrl") or "").strip()
        org = re.sub(r"[^a-z0-9]+", "_", str(opp.get("club_id") or opp.get("org") or opp.get("club") or "unknown").lower()).strip("_") or "unknown"
        title = re.sub(r"[^a-z0-9]+", " ", re.sub(r"\([^)]*\)", " ", str(opp.get("title") or "role").lower())).strip()
        prefix = f"{org}|{title}%"

        try:
            conn = _sq.connect(str(archive_db))
            rkey = None
            if rid:
                row = conn.execute(
                    "SELECT role_key FROM jd_snapshots WHERE role_id = ? ORDER BY captured_utc DESC, snapshot_id DESC LIMIT 1",
                    (rid,),
                ).fetchone()
                if row:
                    rkey = row[0]
            if not rkey and url:
                row = conn.execute(
                    "SELECT role_key FROM jd_snapshots WHERE url = ? ORDER BY captured_utc DESC, snapshot_id DESC LIMIT 1",
                    (url,),
                ).fetchone()
                if row:
                    rkey = row[0]
            if not rkey:
                row = conn.execute(
                    "SELECT role_key FROM jd_snapshots WHERE role_key LIKE ? ORDER BY captured_utc DESC, snapshot_id DESC LIMIT 1",
                    (prefix,),
                ).fetchone()
                if row:
                    rkey = row[0]

            if not rkey:
                conn.close()
                return {"ok": True, "diffs": [], "snapshot_count": 0}

            snap_cnt = int(conn.execute("SELECT COUNT(*) FROM jd_snapshots WHERE role_key = ?", (rkey,)).fetchone()[0])
            rows = conn.execute(
                """
                SELECT diff_utc, days_between, change_ratio, softening_flags, urgency_flags,
                       diff_summary, added_lines_json, removed_lines_json
                FROM jd_diffs
                WHERE role_key = ?
                ORDER BY diff_utc DESC, diff_id DESC
                LIMIT 5
                """,
                (rkey,),
            ).fetchall()
            conn.close()

            diffs = []
            for d_utc, days_b, ratio, s_j, u_j, summ, add_j, rem_j in rows:
                diffs.append({
                    "diff_utc": str(d_utc or ""),
                    "days_between": float(days_b or 0.0),
                    "change_ratio": float(ratio or 0.0),
                    "softening_flags": json.loads(s_j or "[]"),
                    "urgency_flags": json.loads(u_j or "[]"),
                    "diff_summary": str(summ or ""),
                    "added_lines": json.loads(add_j or "[]")[:8],
                    "removed_lines": json.loads(rem_j or "[]")[:8],
                })
            return {"ok": True, "role_key": rkey, "snapshot_count": snap_cnt, "diffs": diffs}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "diffs": []}

    def _broadcast_ui_prefs(self, prefs: dict[str, Any]) -> None:
        js = f"window.dispatchEvent(new CustomEvent('gsr-theme-updated', {{ detail: {json.dumps(prefs)} }}));"
        for win in (getattr(self._ctrl, "full_window", None), getattr(self._ctrl, "widget_window", None)):
            if win is not None:
                try:
                    win.evaluate_js(js)
                except Exception:
                    pass

    def get_ui_prefs(self) -> dict[str, Any]:
        try:
            return {"ok": True, "prefs": load_ui_prefs_file()}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def preview_ui_prefs(self, prefs: dict[str, Any]) -> dict[str, Any]:
        try:
            norm = normalize_ui_prefs(prefs)
            win = getattr(self._ctrl, "widget_window", None)
            if win is not None:
                js = f"window.dispatchEvent(new CustomEvent('gsr-theme-preview', {{ detail: {json.dumps(norm)} }}));"
                try:
                    win.evaluate_js(js)
                except Exception:
                    pass
            return {"ok": True, "prefs": norm}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def save_ui_prefs(self, prefs: dict[str, Any]) -> dict[str, Any]:
        try:
            saved = save_ui_prefs_file(prefs)
            self._broadcast_ui_prefs(saved)
            return {"ok": True, "prefs": saved}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def reset_ui_prefs(self) -> dict[str, Any]:
        try:
            saved = save_ui_prefs_file(DEFAULT_UI_PREFS)
            self._broadcast_ui_prefs(saved)
            return {"ok": True, "prefs": saved}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def open_display_settings(self) -> dict[str, Any]:
        try:
            self._ctrl.show_full_app()
            if getattr(self._ctrl, "full_window", None) is not None:
                js = "setTimeout(function(){ window.dispatchEvent(new CustomEvent('gsr-open-display-settings')); }, 120);"
                self._ctrl.full_window.evaluate_js(js)
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def open_outreach_crm(self, role_id: str = "", filter_mode: str = "due") -> dict[str, Any]:
        try:
            self._ctrl.show_full_app()
            if getattr(self._ctrl, "full_window", None) is not None:
                detail = json.dumps({
                    "roleId": str(role_id or "").strip(),
                    "filter": str(filter_mode or "due").strip() or "due",
                })
                js = f"setTimeout(function(){{ window.dispatchEvent(new CustomEvent('gsr-open-outreach-crm', {{ detail: {detail} }})); }}, 140);"
                self._ctrl.full_window.evaluate_js(js)
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def get_user_store(self) -> dict[str, Any]:
        return self._ctrl.get_user_store()

    def patch_user_store(self, patch: Any = None, delete_keys: Any = None, source: str = "main") -> dict[str, Any]:
        return self._ctrl.patch_user_store(patch, delete_keys, source)

    def seed_user_store(self, seed_map: Any = None, source: str = "main") -> dict[str, Any]:
        return self._ctrl.seed_user_store(seed_map, source)

    def sync_outreach_schedule(self, items: Any) -> dict[str, Any]:
        return self._ctrl.sync_outreach_schedule(items)

    def trigger_outreach_digest(self) -> dict[str, Any]:
        summary = self._ctrl.check_outreach_alerts(force_digest=True)
        return {"ok": True, "summary": summary}

    def preview_boot_splash(self, style: str = "radar_discovery") -> dict[str, Any]:
        return self._ctrl.preview_boot_splash(style)

    def minimize_full_window(self) -> dict[str, Any]:
        return self._ctrl.minimize_full_window()

    def toggle_maximize_full_window(self) -> dict[str, Any]:
        return self._ctrl.toggle_maximize_full_window()

    def start_full_window_resize(self, edge: str = "se") -> dict[str, Any]:
        return self._ctrl.start_full_window_resize(edge)

    def start_full_window_drag(self) -> dict[str, Any]:
        return self._ctrl.start_full_window_drag()

    def close_full_window(self) -> dict[str, Any]:
        return self._ctrl.close_full_window()

    def preview_motion_entrance(self, style_id: str = "") -> dict[str, Any]:
        return self._ctrl.preview_motion_entrance(style_id)

    def notify_crm_updated(self, source: str = "main") -> dict[str, Any]:
        try:
            src = str(source or "main").strip().lower()
            target = (
                getattr(self._ctrl, "full_window", None)
                if src == "widget"
                else getattr(self._ctrl, "widget_window", None)
            )
            if target is not None:
                js = f"window.dispatchEvent(new CustomEvent('gsr-crm-external-sync', {{ detail: {{ source: {json.dumps(src)} }} }}));"
                try:
                    target.evaluate_js(js)
                except Exception:
                    pass
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def _broadcast_cv_updated(self, payload: dict[str, Any]) -> None:
        self._ctrl._push_status_to_widget()
        if self._ctrl.full_window is not None:
            try:
                self._ctrl.full_window.evaluate_js(
                    f"window.dispatchEvent(new CustomEvent('gsr-cv-updated', {{ detail: {json.dumps(payload)} }}));"
                )
            except Exception:
                pass

    def get_cv_vault(self) -> dict[str, Any]:
        if cv_matcher is None:
            return {"ok": False, "error": "cv_matcher unavailable"}
        try:
            return cv_matcher.get_cv_vault_status()
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def upload_cv_to_slot(
        self,
        slot_id: str,
        kind: str = "real",
        display_name: str | None = None,
    ) -> dict[str, Any]:
        if cv_matcher is None:
            return {"ok": False, "error": "cv_matcher unavailable"}
        win = self._ctrl.full_window if self._ctrl.full_visible else (self._ctrl.widget_window or self._ctrl.full_window)
        if win is None:
            return {"ok": False, "error": "No active window"}
        default_dir = str(Path.home() / "Documents")
        if not Path(default_dir).exists():
            default_dir = str(Path.home())
        dialog_type = getattr(getattr(webview, "FileDialog", None), "OPEN", None)
        if dialog_type is None:
            dialog_type = getattr(webview, "OPEN_DIALOG", 10)
        try:
            chosen = win.create_file_dialog(
                dialog_type,
                directory=default_dir,
                allow_multiple=False,
                file_types=(
                    "CV Files (*.pdf;*.docx;*.md;*.txt)",
                    "PDF Files (*.pdf)",
                    "Word Documents (*.docx)",
                    "Markdown Files (*.md;*.txt)",
                    "All files (*.*)",
                ),
            )
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        if not chosen:
            return {"ok": False, "cancelled": True}
        src = Path(chosen[0] if isinstance(chosen, (list, tuple)) else str(chosen))
        try:
            vault_state = cv_matcher.upload_cv_to_slot(slot_id, src, kind=kind, display_name=display_name)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        self._broadcast_cv_updated(vault_state)
        return {"ok": True, "vault": vault_state}

    def rename_cv_slot(
        self,
        slot_id: str,
        new_name: str,
        discipline_id: str | None = None,
        bound_tracks: list[str] | None = None,
    ) -> dict[str, Any]:
        if cv_matcher is None:
            return {"ok": False, "error": "cv_matcher unavailable"}
        try:
            vault_state = cv_matcher.rename_cv_slot(
                slot_id,
                new_name,
                discipline_id=discipline_id,
                bound_tracks=bound_tracks,
            )
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        self._broadcast_cv_updated(vault_state)
        return {"ok": True, "vault": vault_state}

    def delete_cv_slot(self, slot_id: str, kind: str = "real") -> dict[str, Any]:
        if cv_matcher is None:
            return {"ok": False, "error": "cv_matcher unavailable"}
        try:
            vault_state = cv_matcher.delete_cv_slot(slot_id, kind=kind)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        self._broadcast_cv_updated(vault_state)
        return {"ok": True, "vault": vault_state}

    def save_slot_projection(self, slot_id: str, projection_cfg: dict[str, Any]) -> dict[str, Any]:
        if cv_matcher is None:
            return {"ok": False, "error": "cv_matcher unavailable"}
        try:
            vault_state = cv_matcher.save_slot_projection(slot_id, projection_cfg)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        self._broadcast_cv_updated(vault_state)
        return {"ok": True, "vault": vault_state}

    def open_cv_slot_external(self, slot_id: str, kind: str = "real") -> dict[str, Any]:
        if cv_matcher is None:
            return {"ok": False, "error": "cv_matcher unavailable"}
        import os as _os
        import webbrowser as _wb
        try:
            fpath = cv_matcher.get_cv_slot_file_path(slot_id, kind=kind)
            if fpath is None or not fpath.exists():
                return {"ok": False, "error": "No stored file found for this slot"}
            if hasattr(_os, "startfile"):
                _os.startfile(str(fpath))
            else:
                _wb.open(fpath.as_uri())
            return {"ok": True, "path": str(fpath)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def compare_role_across_vault(self, opp: dict[str, Any]) -> dict[str, Any]:
        if cv_matcher is None:
            return {"ok": False, "error": "cv_matcher unavailable"}
        if not isinstance(opp, dict):
            return {"ok": False, "error": "Invalid opportunity payload"}
        d_dir = self._resolve_runtime_data_dir()
        archive_db = d_dir / "cache" / "jd_archive.db"
        if not archive_db.exists():
            alt = Path.cwd() / "data" / "cache" / "jd_archive.db"
            if alt.exists():
                archive_db = alt
        try:
            return cv_matcher.compare_vault_against_role(opp, archive_db_path=archive_db)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def generate_application_pack(
        self,
        opp: dict[str, Any],
        save_dialog: bool = True,
        slot_id: str | None = None,
        use_projection: bool = False,
    ) -> dict[str, Any]:
        if cv_matcher is None:
            return {"ok": False, "error": "cv_matcher unavailable"}
        if not isinstance(opp, dict):
            return {"ok": False, "error": "Invalid opportunity payload"}

        d_dir = self._resolve_runtime_data_dir()
        archive_db = d_dir / "cache" / "jd_archive.db"
        if not archive_db.exists():
            alt = Path.cwd() / "data" / "cache" / "jd_archive.db"
            if alt.exists():
                archive_db = alt
        profiles_p = d_dir / "region_profiles.json"

        try:
            pack = cv_matcher.build_application_pack(
                opp,
                archive_db_path=archive_db,
                profiles_path=profiles_p,
                slot_id=slot_id,
                use_projection=bool(use_projection),
            )
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

        if not save_dialog:
            return pack

        save_res = self.save_text_file(pack["filename"], pack["markdown"])
        return {
            "ok": True,
            "saved": bool(save_res.get("saved")),
            "cancelled": bool(save_res.get("cancelled")),
            "path": save_res.get("path", ""),
            "error": save_res.get("error", ""),
            "filename": pack["filename"],
            "is_projected": bool(pack.get("is_projected")),
            "stats": pack["stats"],
        }

    def get_skill_gap_roadmap(
        self,
        scope: str = "auto",
        slot_id: str | None = None,
        include_projection: bool = False,
    ) -> dict[str, Any]:
        if cv_matcher is None:
            return {"ok": False, "error": "cv_matcher unavailable"}
        d_dir = self._resolve_runtime_data_dir()
        opps_p = d_dir / "opportunities.json"
        if not opps_p.exists():
            alt_opps = Path.cwd() / "data" / "opportunities.json"
            if alt_opps.exists():
                opps_p = alt_opps
        archive_db = d_dir / "cache" / "jd_archive.db"
        if not archive_db.exists():
            alt_db = Path.cwd() / "data" / "cache" / "jd_archive.db"
            if alt_db.exists():
                archive_db = alt_db
        try:
            return cv_matcher.build_skill_gap_roadmap(
                opps_path=opps_p,
                archive_db_path=archive_db,
                scope=scope,
                slot_id=slot_id,
                include_projection=bool(include_projection),
            )
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def save_text_file(self, filename: str, content: str) -> dict[str, Any]:
        safe_name = re.sub(r'[<>:"/\\|?*]+', "-", str(filename or "prep-dossier.md")).strip() or "prep-dossier.md"
        win = self._ctrl.full_window if self._ctrl.full_visible else (self._ctrl.widget_window or self._ctrl.full_window)
        if win is None:
            return {"saved": False, "error": "No active window"}

        ext = Path(safe_name).suffix.lower()
        if ext == ".json":
            file_types = ("JSON Files (*.json)", "All files (*.*)")
        else:
            file_types = ("Markdown Files (*.md)", "Text Files (*.txt)", "All files (*.*)")

        default_dir = str(Path.home() / "Downloads")
        if not Path(default_dir).exists():
            default_dir = str(Path.home())

        dialog_type = getattr(getattr(webview, "FileDialog", None), "SAVE", None)
        if dialog_type is None:
            dialog_type = getattr(webview, "SAVE_DIALOG", 20)

        try:
            chosen = win.create_file_dialog(
                dialog_type,
                directory=default_dir,
                save_filename=safe_name,
                file_types=file_types,
            )
        except Exception as exc:
            return {"saved": False, "error": str(exc)}

        if not chosen:
            return {"saved": False, "cancelled": True}

        target = Path(chosen[0] if isinstance(chosen, (list, tuple)) else str(chosen))
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(str(content or ""), encoding="utf-8", newline="\n")
            return {"saved": True, "path": str(target)}
        except Exception as exc:
            return {"saved": False, "error": str(exc)}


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
        pystray.MenuItem(lambda _: controller.health_label, None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Open Full Map", controller.show_full_app, default=True),
        pystray.MenuItem("Open Coverage & Health Tab", controller.show_health_tab),
        pystray.MenuItem(
            "Show Companion Widget",
            controller.toggle_widget,
            checked=lambda item: controller.widget_visible,
        ),
        pystray.MenuItem(
            "Expand / Collapse Widget",
            controller.toggle_widget_expanded,
            checked=lambda item: controller.widget_expanded,
        ),
        pystray.MenuItem(
            "Widget Always on Top",
            controller.toggle_widget_on_top,
            checked=lambda item: bool(controller.config.get("widget_on_top", True)),
        ),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Check Feed & Health Now", controller.trigger_manual_check),
        pystray.MenuItem(
            lambda _: f"Outreach Follow-Ups ({controller.outreach_due_summary.get('total_due', 0)} Due)",
            controller.open_outreach_from_tray,
        ),
        pystray.MenuItem(
            "Send Outreach Digest Now",
            lambda *_: controller.check_outreach_alerts(force_digest=True),
        ),
        pystray.MenuItem(
            "Outreach Follow-Up Alerts",
            controller.toggle_outreach_alerts,
            checked=lambda item: bool(controller.config.get("notify_outreach_due", True)),
        ),
        pystray.MenuItem("Alert Filter", alert_submenu),
        pystray.MenuItem("Open GitHub Actions", lambda *_: webbrowser.open(DEFAULT_ACTIONS_URL)),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", controller.quit_app),
    )
    return pystray.Icon("GlobalScoutingRadar", icon_img, APP_NAME, menu)


def main() -> None:
    user_cfg = load_json(CONFIG_PATH, {})
    config = {**DEFAULT_CONFIG, **(user_cfg if isinstance(user_cfg, dict) else {})}
    if not str(config.get("feed_url") or "").strip():
        config["feed_url"] = DEFAULT_FEED_URL
    save_json(CONFIG_PATH, config)

    icon_img = make_radar_icon("#7C3AED", save_png=True)

    frontend_dir, data_dir = get_project_dirs()
    httpd: ReusableThreadingTCPServer | None = None
    local_port: int | None = None

    remote_url = str(config.get("remote_app_url", "")).strip()
    if remote_url:
        base_url = remote_url
        widget_url = f"{base_url}{'&' if '?' in base_url else '?'}mode=widget"
    else:
        if not (frontend_dir / HTML_FILENAME).exists():
            raise FileNotFoundError(f"Could not find '{HTML_FILENAME}' in {frontend_dir}.")
        httpd, base_url, local_port = start_local_server(frontend_dir, data_dir)
        if (frontend_dir / WIDGET_HTML_FILENAME).exists():
            widget_url = f"http://127.0.0.1:{local_port}/{WIDGET_HTML_FILENAME}"
        else:
            widget_url = f"{base_url}?mode=widget"

    controller = ScoutingRadarController(base_url, local_port, config, data_dir=data_dir)
    DualRootHTTPHandler._on_cv_updated = controller._push_status_to_widget
    js_bridge = DesktopJSBridge(controller)

    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True

    start_expanded = bool(config.get("widget_start_expanded", False))
    widget_w, widget_h = (
        (WIDGET_EXPANDED_W, WIDGET_EXPANDED_H)
        if start_expanded
        else (WIDGET_COLLAPSED_W, WIDGET_COLLAPSED_H)
    )
    wx, wy = compute_widget_position(widget_w, widget_h)

    import time as _time

    boot_ui_prefs = load_ui_prefs_file()
    boot_store_doc = load_user_store_file()
    boot_motion = (boot_store_doc.get("data") or {}).get("gsr_motion_prefs_v1")
    if not isinstance(boot_motion, dict):
        boot_motion = {}
    splash_style = str(boot_motion.get("splash_style") or "radar_discovery").strip().lower()
    splash_bg = resolve_splash_bg_hex(boot_ui_prefs)
    show_splash = (
        bool(config.get("show_boot_splash", True))
        and splash_style != "off"
        and local_port is not None
        and (frontend_dir / SPLASH_HTML_FILENAME).exists()
    )
    splash_min_ms = max(400, min(3500, int(config.get("boot_splash_min_ms", 1450) or 1450)))

    use_native_splash = bool(show_splash and _native_splash is not None and sys.platform == "win32")
    splash_min_ms = max(2400, min(4600, int(config.get("boot_splash_min_ms", 3350) or 3350)))
    if use_native_splash:
        is_light_boot = str(boot_ui_prefs.get("skin") or "").strip().lower() in _native_splash.LIGHT_SKINS
        controller._splash_started_at = _time.monotonic()
        threading.Thread(
            target=_native_splash.run_native_layered_splash,
            kwargs={
                "size": 440,
                "min_ms": splash_min_ms,
                "max_ms": 5800,
                "is_light": is_light_boot,
                "style": splash_style,
                "ready_event": controller._widget_loaded,
                "stop_event": controller.stop_event,
                "on_finished": lambda: controller.dismiss_splash(reveal_widget=not controller.is_quitting),
            },
            daemon=True,
        ).start()
    elif show_splash:
        sx, sy = compute_splash_position(SPLASH_W, SPLASH_H)
        splash_skin = urllib.parse.quote(str(boot_ui_prefs.get("skin") or "plain_purple"))
        splash_red = "1" if boot_ui_prefs.get("reduced_effects") else "0"
        splash_st_q = urllib.parse.quote(splash_style)
        splash_url = f"http://127.0.0.1:{local_port}/{SPLASH_HTML_FILENAME}?skin={splash_skin}&reduced={splash_red}&splash={splash_st_q}"
        controller._splash_started_at = _time.monotonic()
        controller.splash_window = webview.create_window(
            title=APP_NAME,
            url=splash_url,
            width=SPLASH_W,
            height=SPLASH_H,
            x=sx,
            y=sy,
            resizable=False,
            frameless=True,
            easy_drag=False,
            shadow=True,
            on_top=True,
            background_color=splash_bg,
        )

    controller.widget_window = webview.create_window(
        title=f"{APP_NAME} -- Companion",
        url=widget_url,
        js_api=js_bridge,
        width=widget_w,
        height=widget_h,
        x=wx,
        y=wy,
        min_size=(250, 42),
        hidden=show_splash,
        resizable=False,
        frameless=True,
        easy_drag=False,
        shadow=True,
        on_top=bool(config.get("widget_on_top", True)),
        background_color=splash_bg,
    )
    controller.widget_window.events.closing += controller.on_widget_closing
    controller.widget_window.events.loaded += controller.on_widget_loaded

    saved_fw = controller.state.get("full_window_bounds")
    if _native_splash is not None:
        fw_work = _native_splash.get_primary_monitor_work_rect()
        fw_bounds = _native_splash.clamp_window_bounds(saved_fw, fw_work, min_w=960, min_h=620, default_w=1360, default_h=860)
    else:
        fw_bounds = {"x": None, "y": None, "width": 1360, "height": 860, "maximized": False}

    controller.full_window = webview.create_window(
        title=APP_NAME,
        url=base_url,
        js_api=js_bridge,
        width=int(fw_bounds["width"]),
        height=int(fw_bounds["height"]),
        x=fw_bounds["x"],
        y=fw_bounds["y"],
        min_size=(960, 620),
        hidden=True,
        resizable=True,
        frameless=True,
        easy_drag=False,
        shadow=True,
        background_color=splash_bg,
    )
    controller.full_window.events.closing += controller.on_full_closing
    controller.full_window.events.loaded += controller.on_full_loaded

    controller.tray_icon = build_tray(controller, icon_img)
    threading.Thread(target=controller.tray_icon.run, daemon=True).start()
    threading.Thread(target=controller.poll_loop, daemon=True).start()
    if show_splash and not use_native_splash:
        threading.Thread(target=controller.coordinate_boot_splash, args=(splash_min_ms, 5200), daemon=True).start()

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
