#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

echo "=== [1/5] Installing Linux utilities (sqlite3) ==="
sudo apt-get update -qq
sudo apt-get install -y -qq sqlite3 >/dev/null

echo "=== [2/5] Creating Python 3.13 virtual environment (.venv) ==="
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
VENV_PY="$REPO_ROOT/.venv/bin/python"
"$VENV_PY" -m pip install --upgrade --quiet pip wheel

echo "=== [3/5] Installing Python dependencies (filtering Windows-only packages) ==="
if [ -f "requirements.txt" ]; then
  TMP_REQ="$(mktemp)"
  grep -Ev '^\s*(pywin32|pythonnet|pywebview|pystray|pyinstaller|clr-loader|comtypes|winshell)\b' requirements.txt > "$TMP_REQ" || true
  "$VENV_PY" -m pip install --quiet -r "$TMP_REQ"
  rm -f "$TMP_REQ"
fi

# Ensure core scraper, HTML parsing, Playwright & test packages are installed
"$VENV_PY" -m pip install --quiet requests beautifulsoup4 lxml playwright pytest

echo "=== [4/5] Installing Playwright Chromium & Linux system deps ==="
sudo "$VENV_PY" -m playwright install-deps chromium >/dev/null
"$VENV_PY" -m playwright install chromium

echo "=== [5/5] Verifying environment & data readiness ==="
"$VENV_PY" -c "import requests, bs4, playwright, sqlite3; print('Python imports OK | SQLite', sqlite3.sqlite_version)"
if command -v node >/dev/null 2>&1; then
  echo "Node.js ready: $(node --version) (enables node --check for frontend JS audits)"
fi
if [ -f "data/opportunities.json" ]; then
  echo "Feed ready: data/opportunities.json"
fi
if [ -f "data/scouting_history.db" ]; then
  echo "SQLite DB ready: data/scouting_history.db ($(sqlite3 data/scouting_history.db 'SELECT COUNT(*) FROM jobs_history;' 2>/dev/null || echo '?') rows)"
fi

echo ""
echo "================================================================"
echo " Global Scouting Radar Codespace is READY!"
echo "   Preview map  : python scripts/dev_server.py"
echo "   Scraper help : python registry_tools/direct_scraper.py --help"
echo "   Dry-run test : python registry_tools/direct_scraper.py --dry-run"
echo "   Check runs   : gh run list --limit 5"
echo "================================================================"
