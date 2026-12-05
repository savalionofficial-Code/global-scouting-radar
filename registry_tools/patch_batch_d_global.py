#!/usr/bin/env python3
"""
Global Scouting Radar — Batch D Global ATS, Japanese (JA) & Oceania Patcher
===========================================================================
Surgically upgrades:
  1. registry_tools/direct_scraper.py:
     - Updates SPRING_AUTUMN_LEAGUES (removes jpn_j1 after 2026-27 autumn-spring shift).
     - Adds native Japanese (JA) CJK role detection, discipline classification,
       noise exclusions, and Unicode dedup-key fallback so Japanese titles do not
       strip to empty keys or require ASCII spaces.
     - Expands PT-BR & A-League role terms (análise de mercado, inteligência de
       mercado, scout de base, physical performance scientist, etc.).
     - Adds adapter_gupy() for Brazilian Gupy portals (__NEXT_DATA__ JSON + HTML).
     - Generalizes adapter_redbull_jobs() and _playwright_target_url() so both
       RB Leipzig (DE) and Red Bull Bragantino (PT-BR) work cleanly.
  2. frontend/global-scouting-map.html:
     - Adds "Oceania" to the continent filter pills and updates "5 Continents" -> "6 Continents".

Creates backups before writing.
"""

from __future__ import annotations

import py_compile
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRAPER_PATH = PROJECT_ROOT / "registry_tools" / "direct_scraper.py"
HTML_PATH = PROJECT_ROOT / "frontend" / "global-scouting-map.html"


def patch_scraper(target: Path) -> None:
    if not target.exists():
        print(f"[Error] Missing {target}", file=sys.stderr)
        sys.exit(1)

    raw = target.read_text(encoding="utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    norm = raw.replace("\r\n", "\n")

    if "def adapter_gupy" in norm and "CJK_POSITIVE_RE" in norm:
        print(f"Already patched: {target} already has Batch D Gupy + Japanese (JA) support.")
        return

    patched = norm

    # 1. Remove jpn_j1 from SPRING_AUTUMN_LEAGUES (switched to autumn-spring in 2026-27)
    old_spring = 'SPRING_AUTUMN_LEAGUES = {"usa_mls", "usa_nwsl", "usa_uslc", "bra_s1", "jpn_j1", "swe_all"}'
    new_spring = 'SPRING_AUTUMN_LEAGUES = {"usa_mls", "usa_nwsl", "usa_uslc", "bra_s1", "swe_all"}'
    if old_spring in patched:
        patched = patched.replace(old_spring, new_spring, 1)

    # 2. Expand STRONG_POSITIVE_RE with PT-BR & A-League terms
    old_pos_end = '    r"spelarrekrytering|spillerrekruttering|head\\s+of\\s+performance\\s+services"'
    new_pos_end = (
        '    r"spelarrekrytering|spillerrekruttering|head\\s+of\\s+performance\\s+services|"\n'
        '    r"an[aá]lise\\s+de\\s+mercado|analista\\s+de\\s+mercado|intelig[eê]ncia\\s+de\\s+mercado|scout\\s+de\\s+base|"\n'
        '    r"physical\\s+performance\\s+scient\\w*|performance\\s+scient\\w*"'
    )
    assert old_pos_end in patched, "Could not locate STRONG_POSITIVE_RE Batch C anchor"
    patched = patched.replace(old_pos_end, new_pos_end, 1)

    # 3. Expand DATA_ROLE_RE with PT-BR sports science / data terms
    old_data_end = '    r"dataanalytiker\\w*|datavetare|maskininl[äa]rning"'
    new_data_end = (
        '    r"dataanalytiker\\w*|datavetare|maskininl[äa]rning|"\n'
        '    r"cientista\\s+do\\s+esporte|analista\\s+de\\s+intelig[eê]ncia"'
    )
    assert old_data_end in patched, "Could not locate DATA_ROLE_RE Batch C anchor"
    patched = patched.replace(old_data_end, new_data_end, 1)

    # 4. Expand NEGATIVE_EXCLUDE_RE with PT-BR noise (jovem aprendiz, departamento pessoal, etc.)
    old_neg_end = '    r"reng[øo]ring|bogholder\\w*|kommunikation|l[øo]n\\w*|k[øo]kken|billet\\w*|"'
    new_neg_end = (
        '    r"reng[øo]ring|bogholder\\w*|kommunikation|l[øo]n\\w*|k[øo]kken|billet\\w*|"\n'
        '    r"jovem\\s+aprendiz|departamento\\s+pessoal|atendimento|vendedor\\w*|recep[cç][aã]o|portaria|motorista|"'
    )
    assert old_neg_end in patched, "Could not locate NEGATIVE_EXCLUDE_RE Batch C anchor"
    patched = patched.replace(old_neg_end, new_neg_end, 1)

    # 5. Add Japanese CJK regex block + Japanese skill hint right after REQUIREMENTS_HINTS
    old_req_da = '    "Danish": r"\\bdanish\\b|\\bdansk\\b|\\bkampanalytiker|\\bfodboldscout|\\bfodbold|\\bstudentermedhj[æa]lper",'
    new_req_da = (
        '    "Danish": r"\\bdanish\\b|\\bdansk\\b|\\bkampanalytiker|\\bfodboldscout|\\bfodbold|\\bstudentermedhj[æa]lper",\n'
        '    "Japanese": r"\\bjapanese\\b|スカウト|アナリスト|強化部|分析|データサイエンティスト",'
    )
    assert old_req_da in patched, "Could not locate REQUIREMENTS_HINTS Danish anchor"
    patched = patched.replace(old_req_da, new_req_da, 1)

    cjk_block = (
        '\n'
        'CJK_CHAR_RE = re.compile(r"[\\u3040-\\u30ff\\u3400-\\u4dbf\\u4e00-\\u9fff]")\n'
        'CJK_POSITIVE_RE = re.compile(\n'
        '    r"(スカウト|強化部|戦術分析|映像分析|試合分析|分析担当|アナリスト|"\n'
        '    r"テクニカルスタッフ|パフォーマンスアナリスト|ビデオアナリスト|マッチアナリスト|"\n'
        '    r"スポーツサイエンス|タレントID|データサイエンティスト|データアナリスト|データエンジニア)"\n'
        ')\n'
        'CJK_DATA_RE = re.compile(r"(データサイエンティスト|データアナリスト|データエンジニア|データ分析|機械学習|AIエンジニア)")\n'
        'CJK_VIDEO_RE = re.compile(r"(映像分析|戦術分析|試合分析|ビデオアナリスト|マッチアナリスト|パフォーマンスアナリスト|アナリスト)")\n'
        'CJK_NEGATIVE_RE = re.compile(\n'
        '    r"(セールス|営業|受付|チケット|グッズ|経理|総務|広報|ホームタウン|"\n'
        '    r"スクールコーチ|スクール部|運営スタッフ|イベント|飲食|清掃|警備|理学療法士|トレーナー|管理栄養士)"\n'
        ')\n'
        'CJK_INTERN_RE = re.compile(r"(インターン|学生アルバイト|学生募集)")\n'
        'CJK_VOLUNTEER_RE = re.compile(r"(ボランティア)")\n'
    )
    old_deadline = 'DEADLINE_RE = re.compile(r"\\b(20\\d{2}-\\d{2}-\\d{2})\\b")'
    assert old_deadline in patched, "Could not locate DEADLINE_RE anchor"
    patched = patched.replace(old_deadline, cjk_block + "\n" + old_deadline, 1)

    # 6. Unicode fallback in title_dedup_key so Japanese titles don't become empty strings
    old_dedup_ret = '    t = re.sub(r"[^a-z0-9]+", " ", t).strip()\n    return t'
    new_dedup_ret = (
        '    ascii_key = re.sub(r"[^a-z0-9]+", " ", t).strip()\n'
        '    if ascii_key:\n'
        '        return ascii_key\n'
        '    return re.sub(r"[^\\w]+", " ", t, flags=re.UNICODE).strip()'
    )
    assert old_dedup_ret in patched, "Could not locate title_dedup_key return anchor"
    patched = patched.replace(old_dedup_ret, new_dedup_ret, 1)

    # 7. Allow spaceless CJK titles in is_boilerplate_title
    old_boiler = '    if " " not in t and not is_relevant_football_role(t):\n        return True'
    new_boiler = (
        '    if " " not in t and not is_relevant_football_role(t):\n'
        '        if CJK_CHAR_RE.search(t) and len(t) >= 4:\n'
        '            return False\n'
        '        return True'
    )
    assert old_boiler in patched, "Could not locate is_boilerplate_title space check anchor"
    patched = patched.replace(old_boiler, new_boiler, 1)

    # 8. Add CJK checks inside is_relevant_football_role
    old_rel_check = """    has_strong = bool(STRONG_POSITIVE_RE.search(t))
    has_data = bool(DATA_ROLE_RE.search(t))
    if not (has_strong or has_data):
        return False

    if NEGATIVE_EXCLUDE_RE.search(t):
        if not (has_strong and FOOTBALL_CONTEXT_RE.search(t)):
            return False"""

    new_rel_check = """    has_cjk_pos = bool(CJK_POSITIVE_RE.search(t))
    has_strong = bool(STRONG_POSITIVE_RE.search(t)) or has_cjk_pos
    has_data = bool(DATA_ROLE_RE.search(t)) or bool(CJK_DATA_RE.search(t))
    if not (has_strong or has_data):
        return False

    if CJK_NEGATIVE_RE.search(t) and not has_cjk_pos:
        return False

    if NEGATIVE_EXCLUDE_RE.search(t):
        if not (has_strong and FOOTBALL_CONTEXT_RE.search(t)):
            return False"""

    assert old_rel_check in patched, "Could not locate is_relevant_football_role check anchor"
    patched = patched.replace(old_rel_check, new_rel_check, 1)

    # 9. Add CJK track & discipline detection inside classify_listing
    old_cls_track = """    if INTERN_RE.search(clean_title) or INTERN_RE.search(listing.summary[:250]):
        role_track = "intern"
        intern_type = "unpaid" if UNPAID_INTERN_RE.search(blob) else "paid"
    elif VOLUNTEER_RE.search(clean_title) or VOLUNTEER_RE.search(listing.summary[:250]):
        role_track = "volunteer"
        intern_type = None
    else:
        role_track = "paid"
        intern_type = None"""

    new_cls_track = """    if (
        INTERN_RE.search(clean_title)
        or INTERN_RE.search(listing.summary[:250])
        or CJK_INTERN_RE.search(clean_title)
    ):
        role_track = "intern"
        intern_type = "unpaid" if UNPAID_INTERN_RE.search(blob) else "paid"
    elif (
        VOLUNTEER_RE.search(clean_title)
        or VOLUNTEER_RE.search(listing.summary[:250])
        or CJK_VOLUNTEER_RE.search(clean_title)
    ):
        role_track = "volunteer"
        intern_type = None
    else:
        role_track = "paid"
        intern_type = None"""

    assert old_cls_track in patched, "Could not locate classify_listing role_track anchor"
    patched = patched.replace(old_cls_track, new_cls_track, 1)

    old_cls_disc = """    if DATA_DISCIPLINE_RE.search(clean_title):
        discipline = "Data / Quantitative"
    elif VIDEO_DISCIPLINE_RE.search(clean_title):
        discipline = "Video Analysis\""""

    new_cls_disc = """    if DATA_DISCIPLINE_RE.search(clean_title) or CJK_DATA_RE.search(clean_title):
        discipline = "Data / Quantitative"
    elif VIDEO_DISCIPLINE_RE.search(clean_title) or CJK_VIDEO_RE.search(clean_title):
        discipline = "Video Analysis\""""

    assert old_cls_disc in patched, "Could not locate classify_listing discipline anchor"
    patched = patched.replace(old_cls_disc, new_cls_disc, 1)

    # 10. Generalize adapter_redbull_jobs + insert adapter_gupy right after it
    old_rb = """def adapter_redbull_jobs(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    api_url = "https://jobs.redbull.com/api/search?locale=de&searchText=Leipzig&pageSize=50"
    status, text, err = fetcher.get(api_url)
    if not err and text:
        try:
            payload = json.loads(text)
            rows = (
                payload.get("jobs")
                or payload.get("results")
                or payload.get("items")
                or (payload if isinstance(payload, list) else [])
            )
            listings: list[RawListing] = []
            if isinstance(rows, list):
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    title = clean_text(str(row.get("title") or row.get("name") or ""))
                    slug = str(row.get("slug") or row.get("url") or row.get("applyUrl") or "")
                    job_url = urllib.parse.urljoin("https://jobs.redbull.com/de/", slug) if slug else club["career_url"]
                    loc = clean_text(str(row.get("location") or row.get("city") or "Leipzig"))
                    org = clean_text(str(row.get("company") or row.get("department") or "RB Leipzig"))
                    if title:
                        listings.append(RawListing(title=title, url=job_url, summary=f"{org} {loc}", location=loc, company=org))
            if listings:
                return status, listings, ""
        except Exception:
            pass

    return adapter_multilingual_html(club, fetcher)"""

    new_rb_and_gupy = """def adapter_redbull_jobs(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    locale = "pt" if club.get("league_id") == "bra_s1" else "de"
    search_q = urllib.parse.quote_plus(club.get("company_filter") or club.get("city") or "Leipzig")
    api_url = f"https://jobs.redbull.com/api/search?locale={locale}&searchText={search_q}&pageSize=50"
    base_prefix = "https://jobs.redbull.com/pt-br/" if locale == "pt" else "https://jobs.redbull.com/de/"
    status, text, err = fetcher.get(api_url)
    if not err and text:
        try:
            payload = json.loads(text)
            rows = (
                payload.get("jobs")
                or payload.get("results")
                or payload.get("items")
                or (payload if isinstance(payload, list) else [])
            )
            listings: list[RawListing] = []
            if isinstance(rows, list):
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    title = clean_text(str(row.get("title") or row.get("name") or ""))
                    slug = str(row.get("slug") or row.get("url") or row.get("applyUrl") or "")
                    job_url = urllib.parse.urljoin(base_prefix, slug) if slug else club["career_url"]
                    loc = clean_text(str(row.get("location") or row.get("city") or club.get("city") or ""))
                    org = clean_text(str(row.get("company") or row.get("department") or club["name"]))
                    if title:
                        listings.append(RawListing(title=title, url=job_url, summary=f"{org} {loc}", location=loc, company=org))
            if listings:
                return status, listings, ""
        except Exception:
            pass

    return adapter_multilingual_html(club, fetcher)


def adapter_gupy(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    endpoint = club.get("feed_endpoint") or club["career_url"]
    status, text, err = fetcher.get(endpoint)
    if err or not text:
        return status, [], err or "Empty Gupy HTML"

    listings: list[RawListing] = []
    seen_keys: set[str] = set()

    m = re.search(
        r"<script[^>]*id=[\\"']__NEXT_DATA__[\\"'][^>]*>(.*?)</script>",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if m:
        try:
            payload = json.loads(m.group(1).strip())

            def _walk_gupy(node: Any, depth: int = 0) -> None:
                if depth > 16:
                    return
                if isinstance(node, dict):
                    nm = node.get("name") or node.get("title")
                    if isinstance(nm, str) and any(
                        k in node for k in ("jobUrl", "workplaceType", "careerPageId", "departmentName", "isRemoteWork", "publishedDate")
                    ):
                        cleaned = normalize_job_title(nm)
                        k = title_dedup_key(cleaned, club["name"])
                        if cleaned and k and k not in seen_keys:
                            seen_keys.add(k)
                            jid = str(node.get("id") or "")
                            raw_u = str(node.get("jobUrl") or "")
                            if not raw_u and jid:
                                raw_u = urllib.parse.urljoin(endpoint, f"/jobs/{jid}")
                            full_u = urllib.parse.urljoin(endpoint, raw_u) if raw_u else endpoint
                            city = str(node.get("city") or "")
                            state = str(node.get("state") or "")
                            loc = ", ".join(x for x in (city, state) if x)
                            wtype = str(node.get("workplaceType") or "")
                            dept = str(node.get("departmentName") or node.get("type") or "")
                            desc = clean_text(str(node.get("description") or f"{dept} {wtype} {loc}"))
                            listings.append(
                                RawListing(title=cleaned, url=full_u, summary=desc[:450], location=loc, company=club["name"])
                            )
                    for val in node.values():
                        if isinstance(val, (dict, list)):
                            _walk_gupy(val, depth + 1)
                elif isinstance(node, list):
                    for item in node[:500]:
                        if isinstance(item, (dict, list)):
                            _walk_gupy(item, depth + 1)

            _walk_gupy(payload)
        except Exception:
            pass

    if listings:
        return status, listings, ""

    return adapter_multilingual_html(club, fetcher, override_html=(status, text))"""

    assert old_rb in patched, "Could not locate adapter_redbull_jobs anchor"
    patched = patched.replace(old_rb, new_rb_and_gupy, 1)

    # 11. Wire provider == "gupy" in scrape_single_club()
    old_dispatch = '        elif provider == "redbull_jobs":\n            status, raw_list, err = adapter_redbull_jobs(club, spy)'
    new_dispatch = (
        '        elif provider == "redbull_jobs":\n'
        '            status, raw_list, err = adapter_redbull_jobs(club, spy)\n'
        '        elif provider == "gupy":\n'
        '            status, raw_list, err = adapter_gupy(club, spy)'
    )
    assert old_dispatch in patched, "Could not locate scrape_single_club redbull_jobs dispatch anchor"
    patched = patched.replace(old_dispatch, new_dispatch, 1)

    # 12. Support red_bull_bragantino in _playwright_target_url()
    old_pw_rb = '    if cid == "rb_leipzig":\n        return "https://jobs.redbull.com/de?searchText=Leipzig"'
    new_pw_rb = (
        '    if cid == "rb_leipzig":\n'
        '        return "https://jobs.redbull.com/de?searchText=Leipzig"\n'
        '    if cid == "red_bull_bragantino":\n'
        '        return "https://jobs.redbull.com/pt-br?searchText=Bragantino"'
    )
    assert old_pw_rb in patched, "Could not locate _playwright_target_url rb_leipzig anchor"
    patched = patched.replace(old_pw_rb, new_pw_rb, 1)

    backup = target.with_name(target.name + ".pre_batch_d.bak")
    if not backup.exists():
        shutil.copyfile(target, backup)
        print(f"Created backup: {backup}")

    target.write_text(patched.replace("\n", eol), encoding="utf-8")
    py_compile.compile(str(target), doraise=True)
    print(f"Successfully patched and syntax-verified: {target}")


def patch_map_html(target: Path) -> None:
    if not target.exists():
        print(f"[Warn] Skipped missing {target}")
        return

    raw = target.read_text(encoding="utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    norm = raw.replace("\r\n", "\n")

    patched = norm
    patched = patched.replace(
        'const conts = ["All", "Europe", "North America", "South America", "Asia", "Africa"];',
        'const conts = ["All", "Europe", "North America", "South America", "Asia", "Africa", "Oceania"];',
    )
    patched = patched.replace("5 Continents", "6 Continents")

    if patched == norm:
        print(f"Already includes Oceania / 6 Continents: {target}")
        return

    backup = target.with_name(target.name + ".pre_batch_d.bak")
    if not backup.exists():
        shutil.copyfile(target, backup)
        print(f"Created backup: {backup}")

    target.write_text(patched.replace("\n", eol), encoding="utf-8")
    print(f"Successfully added Oceania continent pill to: {target}")


if __name__ == "__main__":
    s_path = Path(sys.argv[1]) if len(sys.argv) > 1 else SCRAPER_PATH
    h_path = Path(sys.argv[2]) if len(sys.argv) > 2 else HTML_PATH
    patch_scraper(s_path)
    patch_map_html(h_path)
