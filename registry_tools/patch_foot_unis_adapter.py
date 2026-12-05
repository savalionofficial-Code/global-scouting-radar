#!/usr/bin/env python3
"""
Global Scouting Radar -- Foot Unis Shared Ligue 1 Board Adapter Patcher
=======================================================================
Upgrades registry_tools/direct_scraper.py to support the official Foot Unis
French professional clubs job board (https://www.foot-unis.fr/offres-demploi-clubs/).
"""

from __future__ import annotations

import py_compile
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRAPER_PATH = PROJECT_ROOT / "registry_tools" / "direct_scraper.py"

OLD_SHARED_ANCHOR = '    "usl-soccer-jobs/usl-team-jobs",\n)'
NEW_SHARED_ANCHOR = (
    '    "usl-soccer-jobs/usl-team-jobs",\n'
    '    "foot-unis.fr/offres-demploi-clubs",\n'
    ')'
)

FOOT_UNIS_FUNC = """def adapter_foot_unis(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    endpoint = club.get("feed_endpoint") or club["career_url"]
    status, text, err = fetcher.get(endpoint, use_cache=True)
    if err or not text:
        return status, [], err or "Empty Foot Unis HTML"

    listings: list[RawListing] = []
    seen: set[tuple[str, str]] = set()

    if BeautifulSoup is not None:
        soup = BeautifulSoup(text, "html.parser")

        # 1. Primary layout: HTML table rows (Club | Poste | Location/Contract | Date | Link)
        for tr in soup.find_all("tr"):
            cells = [clean_text(td.get_text(" ", strip=True)) for td in tr.find_all(["td", "th"])]
            if len(cells) < 2:
                continue
            low0 = cells[0].lower()
            if low0 in ("clubs", "club", "poste", "offre") and len(cells) <= 4:
                continue
            club_col = cells[0]
            title_col = cells[1]
            if not title_col or len(title_col) < 4:
                continue
            if title_col.lower() in ("poste", "intitule", "date de publication") or "intitul" in title_col.lower():
                continue
            href = ""
            for a in tr.find_all("a", href=True):
                h = (a.get("href") or "").strip()
                if h and not h.lower().startswith(("javascript:", "mailto:", "#")):
                    href = urllib.parse.urljoin(endpoint, h)
                    break
            url = href or endpoint
            extra = " ".join(cells[2:])
            key = (club_col.lower(), title_col.lower())
            if key not in seen:
                seen.add(key)
                listings.append(
                    RawListing(
                        title=normalize_job_title(title_col),
                        url=url,
                        summary=clean_text(f"{club_col} {extra}")[:450],
                        location=cells[2] if len(cells) > 2 else "",
                        company=club_col,
                    )
                )

        # 2. Secondary layout: structured card/article containers if table rows were absent
        if not listings:
            for block in soup.find_all(["article", "li", "div"], class_=re.compile(r"(offre|job|item|card|post)", re.I)):
                h = block.find(["h2", "h3", "h4", "strong"])
                if not h:
                    continue
                title_txt = clean_text(h.get_text(" ", strip=True))
                full_txt = clean_text(block.get_text(" ", strip=True))
                if len(title_txt) < 4 or len(full_txt) > 900:
                    continue
                a = block.find("a", href=True)
                url = urllib.parse.urljoin(endpoint, a["href"]) if a and a.get("href") else endpoint
                key = ("card", title_txt.lower())
                if key not in seen:
                    seen.add(key)
                    listings.append(
                        RawListing(
                            title=normalize_job_title(title_txt),
                            url=url,
                            summary=full_txt[:450],
                            company=full_txt[:140],
                        )
                    )

    if listings:
        return status, listings, ""

    return adapter_multilingual_html(club, fetcher, override_html=(status, text))


"""

OLD_GUPY_DEF = "def adapter_gupy("
OLD_GUPY_DISPATCH = (
    '        elif provider == "gupy":\n'
    '            status, raw_list, err = adapter_gupy(club, spy)'
)
NEW_GUPY_DISPATCH = (
    '        elif provider == "gupy":\n'
    '            status, raw_list, err = adapter_gupy(club, spy)\n'
    '        elif provider == "foot_unis":\n'
    '            status, raw_list, err = adapter_foot_unis(club, spy)'
)


def patch_scraper(target: Path) -> None:
    if not target.exists():
        print(f"[Error] Missing {target}", file=sys.stderr)
        sys.exit(1)

    raw = target.read_text(encoding="utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    norm = raw.replace("\r\n", "\n")

    if "def adapter_foot_unis" in norm and "foot-unis.fr/offres-demploi-clubs" in norm:
        print(f"Already patched: {target} already has Foot Unis shared board adapter.")
        return

    patched = norm
    assert OLD_SHARED_ANCHOR in patched, "Could not locate SHARED_TEAMWORK_PATTERNS anchor"
    patched = patched.replace(OLD_SHARED_ANCHOR, NEW_SHARED_ANCHOR, 1)

    assert OLD_GUPY_DEF in patched, "Could not locate def adapter_gupy anchor"
    patched = patched.replace(OLD_GUPY_DEF, FOOT_UNIS_FUNC + OLD_GUPY_DEF, 1)

    assert OLD_GUPY_DISPATCH in patched, "Could not locate scrape_single_club gupy dispatch anchor"
    patched = patched.replace(OLD_GUPY_DISPATCH, NEW_GUPY_DISPATCH, 1)

    backup = target.with_name(target.name + ".pre_foot_unis.bak")
    if not backup.exists():
        shutil.copyfile(target, backup)
        print(f"Created backup: {backup}")

    target.write_text(patched.replace("\n", eol), encoding="utf-8")
    py_compile.compile(str(target), doraise=True)
    print(f"Successfully patched and syntax-verified: {target}")


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else SCRAPER_PATH
    patch_scraper(p)