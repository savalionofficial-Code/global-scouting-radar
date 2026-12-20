#!/usr/bin/env python3
"""
Lightweight Codespaces / Browser Preview Server for Global Scouting Radar.
Mirrors desktop/desktop_app.py's DualRootHTTPHandler:
  - Serves frontend/ at /  (redirects / -> /global-scouting-map.html)
  - Serves data/     at /data/
  - Enforces UTF-8 MIME types for .js and .geojson + Cache-Control: no-store
"""
from __future__ import annotations

import argparse
import http.server
import posixpath
import socketserver
import urllib.parse
from functools import partial
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"
DATA_DIR = ROOT / "data"


class DualRootDevHandler(http.server.SimpleHTTPRequestHandler):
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

    def __init__(self, *args: Any, frontend_dir: Path, data_dir: Path, **kwargs: Any) -> None:
        self._frontend_dir = frontend_dir.resolve()
        self._data_dir = data_dir.resolve()
        super().__init__(*args, directory=str(self._frontend_dir), **kwargs)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        super().end_headers()

    def do_GET(self) -> None:
        clean = urllib.parse.urlsplit(self.path).path
        if clean in ("", "/"):
            self.send_response(302)
            self.send_header("Location", "/global-scouting-map.html")
            self.end_headers()
            return
        super().do_GET()

    def translate_path(self, path: str) -> str:
        clean_path = urllib.parse.urlsplit(path).path
        norm = posixpath.normpath(urllib.parse.unquote(clean_path))
        if norm == "/data" or norm.startswith("/data/"):
            rel = norm[len("/data/"):] if norm.startswith("/data/") else ""
            parts = [p for p in rel.split("/") if p and p not in (".", "..")]
            return str(self._data_dir.joinpath(*parts))
        return super().translate_path(path)


class ReusableTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True


def main() -> None:
    ap = argparse.ArgumentParser(description="Serve Global Scouting Radar frontend + /data/ for browser/Codespaces preview.")
    ap.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0 for Codespaces port forwarding).")
    ap.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000).")
    args = ap.parse_args()

    handler = partial(DualRootDevHandler, frontend_dir=FRONTEND_DIR, data_dir=DATA_DIR)
    with ReusableTCPServer((args.host, args.port), handler) as httpd:
        print(f"Serving Global Scouting Radar at http://127.0.0.1:{args.port}/global-scouting-map.html")
        print(f"  frontend/ -> /      ({FRONTEND_DIR})")
        print(f"  data/     -> /data/ ({DATA_DIR})")
        print("Press Ctrl+C to stop.")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped dev server.")


if __name__ == "__main__":
    main()
