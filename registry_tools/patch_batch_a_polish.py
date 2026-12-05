#!/usr/bin/env python3
"""
Batch A Polish Patcher (direct_scraper.py + clubs_registry.json)
================================================================
Fixes the 4 items surfaced during the Batch A dry-run audit:
  1. BARE_SECTION_HEADERS: blocks compound section labels ("Recruitment & scouting",
     "Football Analysis & Scouting", etc.) so Motherwell's nav heading is ignored.
  2. VIDEO_DISCIPLINE_RE: adds \w* suffixes so "Performance Analyst" / "Match Analyst"
     classify as "Video Analysis" instead of "Scouting / Talent ID".
  3. Card CTA Link Resolver (_extract_dom_elements + adapter_multilingual_html):
     when an <a> uses generic CTA text ("View details", "View", "More info",
     "Find out more"), resolves its title from the enclosing card's unique heading —
     capturing real detail URLs on Wrexham (Talos), Celtic, Hibernian, and Rangers.
  4. Falkirk FC (clubs_registry.json): points feed_endpoint to WordPress RSS
     (https://falkirkfc.co.uk/feed/) with career_url kept at /news/ as fallback.
"""

from __future__ import annotations

import json
import py_compile
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRAPER_PATH = PROJECT_ROOT / "registry_tools" / "direct_scraper.py"
REGISTRY_PATH = PROJECT_ROOT / "data" / "clubs_registry.json"


def patch_scraper(target: Path) -> None:
    if not target.exists():
        print(f"[Error] Missing {target}", file=sys.stderr)
        sys.exit(1)

    raw = target.read_text(encoding="utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    norm = raw.replace("\r\n", "\n")

    if (
        "recruitment & scouting" in norm
        and "performance\\s+analy\\w*" in norm
        and "_resolve_cta_card_heading" in norm
        and "heading_candidates" in norm
    ):
        print(f"Already patched: {target} already has Batch A polish fixes.")
        return

    patched = norm

    # 1. Expand GENERIC_CTA_LINKS
    old_cta = '    "view details",\n'
    new_cta = (
        '    "view details",\n'
        '    "view",\n'
        '    "view job",\n'
        '    "view role",\n'
        '    "find out more",\n'
    )
    if '"find out more",' not in patched:
        assert old_cta in patched, "Could not locate GENERIC_CTA_LINKS anchor"
        patched = patched.replace(old_cta, new_cta, 1)

    # 2. Expand BARE_SECTION_HEADERS to block "Recruitment & scouting" etc.
    old_bare = '    "presse, scouting & medias",\n}'
    new_bare = (
        '    "presse, scouting & medias",\n'
        '    "recruitment & scouting",\n'
        '    "recruitment and scouting",\n'
        '    "scouting & recruitment",\n'
        '    "scouting and recruitment",\n'
        '    "analysis & scouting",\n'
        '    "scouting & analysis",\n'
        '    "football analysis & scouting",\n'
        '    "performance & analysis",\n'
        '}'
    )
    if '"recruitment & scouting"' not in patched:
        assert old_bare in patched, "Could not locate BARE_SECTION_HEADERS anchor"
        patched = patched.replace(old_bare, new_bare, 1)

    # 3. Fix VIDEO_DISCIPLINE_RE word-boundary truncation on Performance/Match/Tactical Analyst
    old_vid = (
        'VIDEO_DISCIPLINE_RE = re.compile(\n'
        '    r"\\b(video|performance\\s+analy|opposition|match\\s+analy|tactical\\s+analy|"\n'
        '    r"spielanaly|wedstrijdanaly|prestatieanalist|analyste|tagging|coding|set[- ]?piece)\\b",\n'
        '    re.IGNORECASE,\n'
        ')'
    )
    new_vid = (
        'VIDEO_DISCIPLINE_RE = re.compile(\n'
        '    r"\\b(video|performance\\s+analy\\w*|opposition|match\\s+analy\\w*|tactical\\s+analy\\w*|"\n'
        '    r"spielanaly\\w*|wedstrijdanaly\\w*|prestatieanalist\\w*|analyste\\w*|tagging|coding|set[- ]?piece)\\b",\n'
        '    re.IGNORECASE,\n'
        ')'
    )
    if old_vid in patched:
        patched = patched.replace(old_vid, new_vid, 1)

    # 4a. Upgrade BeautifulSoup branch in _extract_dom_elements to resolve CTA links to card headings
    old_anchor_loop = """        anchors: list[tuple[str, str, str]] = []
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            txt = clean_text(a.get_text(" ", strip=True))
            parent = a.find_parent(["tr", "li", "article", "div"])
            if parent and len(clean_text(parent.get_text(" ", strip=True))) <= len(txt) + 14:
                gp = parent.find_parent(["tr", "li", "article", "div"])
                if gp is not None:
                    parent = gp
            ctx = clean_text(parent.get_text(" ", strip=True))[:520] if parent else txt
            if txt:
                anchors.append((href, txt, ctx))"""

    new_anchor_loop = """        def _resolve_cta_card_heading(a_tag, base_parent):
            cand = base_parent
            for _ in range(3):
                if cand is None:
                    break
                hs = cand.find_all(["h2", "h3", "h4", "h5"])
                if len(hs) == 1:
                    h_txt = clean_text(hs[0].get_text(" ", strip=True))
                    if 4 <= len(h_txt) <= 130 and h_txt.lower() not in GENERIC_CTA_LINKS:
                        return h_txt, clean_text(cand.get_text(" ", strip=True))[:520]
                if len(hs) > 1:
                    break
                cand = cand.find_parent(["tr", "li", "article", "div", "section"])
            return "", ""

        anchors: list[tuple[str, str, str]] = []
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            txt = clean_text(a.get_text(" ", strip=True))
            parent = a.find_parent(["tr", "li", "article", "div"])
            if parent and len(clean_text(parent.get_text(" ", strip=True))) <= len(txt) + 14:
                gp = parent.find_parent(["tr", "li", "article", "div"])
                if gp is not None:
                    parent = gp
            ctx = clean_text(parent.get_text(" ", strip=True))[:520] if parent else txt
            if txt and normalize_job_title(txt).lower() in GENERIC_CTA_LINKS:
                resolved_t, resolved_ctx = _resolve_cta_card_heading(a, parent)
                if resolved_t:
                    txt = resolved_t
                    ctx = resolved_ctx or ctx
            if txt:
                anchors.append((href, txt, ctx))"""

    if "_resolve_cta_card_heading" not in patched:
        assert old_anchor_loop in patched, "Could not locate anchor loop in _extract_dom_elements"
        patched = patched.replace(old_anchor_loop, new_anchor_loop, 1)

    # 4b. Also resolve CTA links against heading context in adapter_multilingual_html (covers stdlib parser too)
    old_mh_anchors = """    for href, title, ctx in anchors:
        if href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        cleaned = normalize_job_title(title)
        if len(cleaned) < 5 or len(cleaned) > 160 or cleaned.lower() in GENERIC_CTA_LINKS:
            continue"""

    new_mh_anchors = """    heading_candidates = [
        normalize_job_title(ht)
        for ht, _ in headings
        if 4 <= len(normalize_job_title(ht)) <= 130
        and normalize_job_title(ht).lower() not in GENERIC_CTA_LINKS
    ]

    for href, title, ctx in anchors:
        if href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        cleaned = normalize_job_title(title)
        if cleaned.lower() in GENERIC_CTA_LINKS and ctx and heading_candidates:
            ctx_low = ctx.lower()
            matched_hs = [h for h in heading_candidates if h.lower() in ctx_low]
            if len(matched_hs) == 1:
                cleaned = matched_hs[0]
        if len(cleaned) < 5 or len(cleaned) > 160 or cleaned.lower() in GENERIC_CTA_LINKS:
            continue"""

    if "heading_candidates" not in patched:
        assert old_mh_anchors in patched, "Could not locate anchors loop in adapter_multilingual_html"
        patched = patched.replace(old_mh_anchors, new_mh_anchors, 1)

    backup = target.with_name(target.name + ".pre_polish.bak")
    if not backup.exists():
        shutil.copyfile(target, backup)
        print(f"Created backup: {backup}")

    target.write_text(patched.replace("\n", eol), encoding="utf-8")
    py_compile.compile(str(target), doraise=True)
    print(f"Successfully patched and syntax-verified: {target}")


def patch_registry(target: Path) -> None:
    if not target.exists():
        print(f"[Warn] Missing {target}; skipping Falkirk RSS update.")
        return

    reg = json.loads(target.read_text(encoding="utf-8"))
    updated = False
    for club in reg.get("clubs", []):
        if club.get("club_id") == "falkirk":
            if club.get("feed_endpoint") != "https://falkirkfc.co.uk/feed/":
                club["feed_endpoint"] = "https://falkirkfc.co.uk/feed/"
                club["notes"] = "Falkirk FC WordPress RSS feed (with /news/ HTML fallback)."
                updated = True
            break

    if updated:
        target.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Updated Falkirk feed_endpoint to WordPress RSS in: {target}")
    else:
        print(f"Falkirk already configured (or not present) in: {target}")


if __name__ == "__main__":
    s_path = Path(sys.argv[1]) if len(sys.argv) > 1 else SCRAPER_PATH
    r_path = Path(sys.argv[2]) if len(sys.argv) > 2 else REGISTRY_PATH
    patch_scraper(s_path)
    patch_registry(r_path)
