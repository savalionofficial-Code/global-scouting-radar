#!/usr/bin/env python3
"""
Global Scouting Radar — Cloud Resilience & Workday 429 Patcher
==============================================================
Fixes the cloud-runner HTTP 429s (PSG, Southampton, Aston Villa, Toronto FC)
and 20s read timeouts (Bayern Munich, Lyngby Boldklub) seen in GitHub Actions:

  1. Enforces a shared 3.2s minimum interval across ALL *.myworkdayjobs.com
     requests (preventing concurrent thread bursts from one Azure runner IP).
  2. Adds a thread-safe cross-thread host cooldown (_record_host_cooldown) so
     if ANY Workday tenant returns HTTP 429, all Workday threads pause cleanly
     for the cooldown window (16s -> 28s) instead of hammering the rate limit.
  3. Adds an outer 429 cooldown-and-retry loop in adapter_workday_cxs() and
     caps pagination at 8 pages (160 jobs/tenant) to reduce burst load on
     multi-sport Workday portals like MLSE (Toronto FC).
  4. Bumps SharedHTTPFetcher default read timeout from 20s -> 30s and raises
     429 backoff ceiling from 10s -> 25s.

Creates registry_tools/direct_scraper.py.pre_cloud_resilience.bak before writing.
"""

from __future__ import annotations

import py_compile
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRAPER_PATH = PROJECT_ROOT / "registry_tools" / "direct_scraper.py"

OLD_FETCHER_HEAD = """class SharedHTTPFetcher:
    def __init__(self, timeout: int = 20, retries: int = 2) -> None:"""

NEW_FETCHER_HEAD = """_HOST_COOLDOWN_LOCK = threading.Lock()
_HOST_COOLDOWN_UNTIL: dict[str, float] = {}


def _record_host_cooldown(url: str, cooldown_sec: float) -> None:
    host = urllib.parse.urlparse(url).netloc.lower()
    bucket, _ = SharedHTTPFetcher._min_interval_for_host(host)
    until = time.monotonic() + max(1.0, cooldown_sec)
    with _HOST_COOLDOWN_LOCK:
        prev = _HOST_COOLDOWN_UNTIL.get(bucket, 0.0)
        if until > prev:
            _HOST_COOLDOWN_UNTIL[bucket] = until


class SharedHTTPFetcher:
    def __init__(self, timeout: int = 30, retries: int = 2) -> None:"""

OLD_MIN_INTERVAL = """    @staticmethod
    def _min_interval_for_host(host: str) -> tuple[str, float]:
        h = host.lower()
        for suffix, gap in HOST_SUFFIX_MIN_INTERVAL_SEC:
            if h == suffix or h.endswith(f".{suffix}"):
                return suffix, gap
        return h, 0.0"""

NEW_MIN_INTERVAL = """    @staticmethod
    def _min_interval_for_host(host: str) -> tuple[str, float]:
        h = host.lower()
        if h == "myworkdayjobs.com" or h.endswith(".myworkdayjobs.com"):
            return "myworkdayjobs.com", 3.2
        for suffix, gap in HOST_SUFFIX_MIN_INTERVAL_SEC:
            if h == suffix or h.endswith(f".{suffix}"):
                return suffix, gap
        return h, 0.0"""

OLD_THROTTLE = """        with lock:
            last = self._host_last_ts.get(bucket, 0.0)
            wait = min_gap - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
            self._host_last_ts[bucket] = time.monotonic()"""

NEW_THROTTLE = """        with lock:
            now = time.monotonic()
            last = self._host_last_ts.get(bucket, 0.0)
            with _HOST_COOLDOWN_LOCK:
                cooldown_until = _HOST_COOLDOWN_UNTIL.get(bucket, 0.0)
            target_ts = max(last + min_gap, cooldown_until)
            wait = target_ts - now
            if wait > 0:
                time.sleep(wait)
            self._host_last_ts[bucket] = time.monotonic()"""

OLD_BACKOFF = """    @staticmethod
    def _backoff_seconds(attempt: int, retry_after: str | None = None, is_429: bool = False) -> float:
        if retry_after:
            try:
                return min(12.0, max(1.0, float(retry_after)))
            except ValueError:
                pass
        if is_429:
            return min(10.0, 2.5 * (attempt + 1))
        return 0.9 * (attempt + 1)"""

NEW_BACKOFF = """    @staticmethod
    def _backoff_seconds(attempt: int, retry_after: str | None = None, is_429: bool = False) -> float:
        if retry_after:
            try:
                return min(30.0, max(2.0, float(retry_after)))
            except ValueError:
                pass
        if is_429:
            return min(25.0, 6.0 * (attempt + 1))
        return 0.9 * (attempt + 1)"""

OLD_WORKDAY_LOOP = """    for _ in range(10):
        payload = {"appliedFacets": {}, "limit": limit, "offset": offset, "searchText": ""}
        status, data, err = fetcher.post_json(endpoint, payload)
        last_status = status
        if err or not isinstance(data, dict):
            # If we already retrieved earlier pages before a late 429, return partial data cleanly
            if listings and status == 429:
                return 200, listings, ""
            return status, listings, err or "Invalid Workday JSON\""""

NEW_WORKDAY_LOOP = """    for _ in range(8):
        payload = {"appliedFacets": {}, "limit": limit, "offset": offset, "searchText": ""}
        status, data, err = None, None, ""
        for wd_attempt in range(3):
            status, data, err = fetcher.post_json(endpoint, payload)
            last_status = status
            if status == 429:
                cooldown = 16.0 if wd_attempt == 0 else 28.0
                _record_host_cooldown(endpoint, cooldown)
                if wd_attempt < 2:
                    time.sleep(cooldown)
                    continue
            break
        if err or not isinstance(data, dict):
            # If we already retrieved earlier pages before a late 429, return partial data cleanly
            if listings and status == 429:
                return 200, listings, ""
            return status, listings, err or "Invalid Workday JSON\""""


def patch_scraper(target: Path) -> None:
    if not target.exists():
        print(f"[Error] Missing {target}", file=sys.stderr)
        sys.exit(1)

    raw = target.read_text(encoding="utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    norm = raw.replace("\r\n", "\n")

    if "_HOST_COOLDOWN_UNTIL" in norm and "def _record_host_cooldown" in norm:
        print(f"Already patched: {target} already has cloud resilience & Workday 429 cooldown.")
        return

    replacements = [
        ("SharedHTTPFetcher header + timeout=30", OLD_FETCHER_HEAD, NEW_FETCHER_HEAD),
        ("myworkdayjobs.com 3.2s throttle", OLD_MIN_INTERVAL, NEW_MIN_INTERVAL),
        ("_throttle_host shared cooldown", OLD_THROTTLE, NEW_THROTTLE),
        ("_backoff_seconds 429 ceiling", OLD_BACKOFF, NEW_BACKOFF),
        ("adapter_workday_cxs 429 cooldown retry loop", OLD_WORKDAY_LOOP, NEW_WORKDAY_LOOP),
    ]

    patched = norm
    for label, old, new in replacements:
        if old not in patched:
            print(f"[Error] Could not locate anchor '{label}' in {target}", file=sys.stderr)
            sys.exit(2)
        patched = patched.replace(old, new, 1)

    backup = target.with_name(target.name + ".pre_cloud_resilience.bak")
    if not backup.exists():
        shutil.copyfile(target, backup)
        print(f"Created backup: {backup}")

    target.write_text(patched.replace("\n", eol), encoding="utf-8")
    py_compile.compile(str(target), doraise=True)
    print(f"Successfully patched and syntax-verified: {target}")
    print("  + Workday suffix throttle locked to 3.2s across all *.myworkdayjobs.com tenants")
    print("  + Cross-thread host cooldown (16s -> 28s) triggered on any Workday HTTP 429")
    print("  + Default HTTP read timeout raised 20s -> 30s (for Bayern Munich & Lyngby Boldklub)")


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else SCRAPER_PATH
    patch_scraper(p)
