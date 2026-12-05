#!/usr/bin/env python3
"""
Global Scouting Radar — Batch B Multilingual ES/IT/PT Classifier & Cross-Brand Fix
==================================================================================
Surgically upgrades registry_tools/direct_scraper.py with:
  1. Full Spanish (ES), Italian (IT), Portuguese (PT), and expanded French (FR)
     scouting, video analysis, and football data role regex patterns across:
       - STRONG_POSITIVE_RE
       - DATA_ROLE_RE
       - NEGATIVE_EXCLUDE_RE
       - FOOTBALL_CONTEXT_RE
       - INTERN_RE / UNPAID_INTERN_RE / VOLUNTEER_RE / REMOTE_RE
       - DATA_DISCIPLINE_RE / VIDEO_DISCIPLINE_RE
       - REQUIREMENTS_HINTS (adds Spanish, Italian, Portuguese)
  2. Cross-brand TeamWork Online exclusion guard in apply_company_filter() so
     Seattle Sounders FC does not duplicate Seattle Reign FC internships (and
     Orlando City SC does not duplicate Orlando Pride roles).

Creates registry_tools/direct_scraper.py.pre_batch_b.bak before writing.
"""

from __future__ import annotations

import py_compile
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRAPER_PATH = PROJECT_ROOT / "registry_tools" / "direct_scraper.py"


def patch_scraper(target: Path) -> None:
    if not target.exists():
        print(f"[Error] Missing {target}", file=sys.stderr)
        sys.exit(1)

    raw = target.read_text(encoding="utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    norm = raw.replace("\r\n", "\n")

    if "ojeador" in norm and "osservatore" in norm and "olheiro" in norm and "CROSS_BRAND_EXCLUSIONS" in norm:
        print(f"Already patched: {target} already has Batch B ES/IT/PT multilingual classifier.")
        return

    patched = norm

    # 1. Expand STRONG_POSITIVE_RE with ES / IT / PT / FR sporting terms
    old_pos_end = '    r"d[eé]pistage|analytique\\s+sportive|intelligence\\s+sportive"'
    new_pos_end = (
        '    r"d[eé]pistage|analytique\\s+sportive|intelligence\\s+sportive|"\n'
        '    r"stagiaire\\s+sports?\\s+scien\\w*|analyste\\s+(?:match|data|donn[eé]es|football)|"\n'
        '    r"ojeador\\w*|captaci[oó]n\\s+de\\s+talento|secretar[ií]a\\s+t[eé]cnica|"\n'
        '    r"analista\\s+(?:t[aá]ctico|de\\s+v[ií]deo|de\\s+rendimiento|de\\s+f[uú]tbol|de\\s+partido|de\\s+rivales|de\\s+datos)|"\n'
        '    r"an[aá]lisis\\s+(?:t[aá]ctico|de\\s+v[ií]deo|de\\s+rendimiento)|inteligencia\\s+deportiva|"\n'
        '    r"osservatore(?:\\s+(?:calcistico|calcio|giovanile))?|area\\s+scouting|responsabile\\s+scouting|"\n'
        '    r"analista\\s+(?:tattico|video|calcio|di\\s+performance|delle\\s+prestazioni)|analisi\\s+tattica|"\n'
        '    r"olheiro\\w*|prospec[cç][aã]o\\s+(?:desportiva|de\\s+talentos|de\\s+jogadores)|"\n'
        '    r"analista\\s+(?:de\\s+jogo|de\\s+v[ií]deo|t[aá]tico|de\\s+desempenho|de\\s+performance|desportivo)|"\n'
        '    r"an[aá]lise\\s+(?:de\\s+jogo|t[aá]tica|de\\s+v[ií]deo|de\\s+desempenho)|observa[cç][aã]o\\s+e\\s+an[aá]lise"'
    )
    assert old_pos_end in patched, "Could not locate STRONG_POSITIVE_RE end anchor"
    patched = patched.replace(old_pos_end, new_pos_end, 1)

    # 2. Expand DATA_ROLE_RE with ES / IT / PT / FR data science & sports science terms
    old_data_end = '    r"stage\\s+data|werkstudent\\s+(?:ki|ai|data|bi)"'
    new_data_end = (
        '    r"stage\\s+data|werkstudent\\s+(?:ki|ai|data|bi)|"\n'
        '    r"cient[ií]fico\\s+de\\s+datos|ingeniero\\s+de\\s+datos|analista\\s+de\\s+datos|"\n'
        '    r"scienziato\\s+dei\\s+dati|ingegnere\\s+dei\\s+dati|analista\\s+dati|"\n'
        '    r"cientista\\s+de\\s+dados|engenheiro\\s+de\\s+dados|analista\\s+de\\s+dados|"\n'
        '    r"stagiaire\\s+data|ing[eé]nieur\\s+data"'
    )
    assert old_data_end in patched, "Could not locate DATA_ROLE_RE end anchor"
    patched = patched.replace(old_data_end, new_data_end, 1)

    # 3. Expand NEGATIVE_EXCLUDE_RE with ES / IT / PT stadium/commercial noise
    old_neg_end = '    r"billetterie|comptable|accueil|nettoyage|kin[eé]sith[eé]rapeute|presse|m[eé]dias|"'
    new_neg_end = (
        '    r"billetterie|comptable|accueil|nettoyage|kin[eé]sith[eé]rapeute|presse|m[eé]dias|"\n'
        '    r"taquilla\\w*|limpieza|seguridad|camarero\\w*|cocinero\\w*|tienda|contabilidad|recursos\\s+humanos|fisioterapeuta|mantenimiento|"\n'
        '    r"biglietteria|pulizie|sicurezza|cameriere|cuoco|vendite|contabilit[aà]|risorse\\s+umane|fisioterapista|manutenzione|hostess|magazziniere|"\n'
        '    r"bilheteira|limpeza|seguran[cç]a|cozinheiro|loja|contabilidade|rececionista|manuten[cç][aã]o|armaz[eé]m|"'
    )
    assert old_neg_end in patched, "Could not locate NEGATIVE_EXCLUDE_RE anchor"
    patched = patched.replace(old_neg_end, new_neg_end, 1)

    # 4. Expand FOOTBALL_CONTEXT_RE with ES / IT / PT football terms
    old_ctx = 'r"\\b(football|soccer|sporting|first\\s+team|academy|player|recruitment|scout|match|tactical|nlz|jeugd|voetbal|fu[sß]ball|spiel)\\b"'
    new_ctx = 'r"\\b(football|soccer|sporting|first\\s+team|academy|player|recruitment|scout|match|tactical|nlz|jeugd|voetbal|fu[sß]ball|spiel|f[uú]tbol|cantera|calcio|primavera|futebol|forma[cç][aã]o|equipe\\s+pro|centre\\s+de\\s+formation)\\b"'
    assert old_ctx in patched, "Could not locate FOOTBALL_CONTEXT_RE anchor"
    patched = patched.replace(old_ctx, new_ctx, 1)

    # 5. Expand INTERN_RE, VOLUNTEER_RE, REMOTE_RE
    old_intern = 'r"stage|stagiair\\w*|sandwich\\s+year|student\\s+analyst|bsc\\s+placement|msc\\s+placement)\\b"'
    new_intern = 'r"stage|stagiair\\w*|alternan\\w*|becario\\w*|pr[aá]cticas|tirocin\\w*|est[aá]gio|estagi[aá]ri\\w*|sandwich\\s+year|student\\s+analyst|bsc\\s+placement|msc\\s+placement)\\b"'
    assert old_intern in patched, "Could not locate INTERN_RE anchor"
    patched = patched.replace(old_intern, new_intern, 1)

    old_vol = 'r"\\b(volunteer|voluntary|unpaid\\s+scout|vrijwillig\\w*|ehrenamt\\w*|b[eé]n[eé]vole)\\b"'
    new_vol = 'r"\\b(volunteer|voluntary|unpaid\\s+scout|vrijwillig\\w*|ehrenamt\\w*|b[eé]n[eé]vole|voluntario\\w*|volontario\\w*|volunt[aá]rio\\w*)\\b"'
    assert old_vol in patched, "Could not locate VOLUNTEER_RE anchor"
    patched = patched.replace(old_vol, new_vol, 1)

    old_rem = 'r"\\b(remote|home[- ]?based|work\\s+from\\s+home|homeoffice|thuiswerk\\w*|t[eé]l[eé]travail)\\b"'
    new_rem = 'r"\\b(remote|home[- ]?based|work\\s+from\\s+home|homeoffice|thuiswerk\\w*|t[eé]l[eé]travail|remoto|teletrabajo|smart\\s+working|lavoro\\s+agile|teletrabalho)\\b"'
    assert old_rem in patched, "Could not locate REMOTE_RE anchor"
    patched = patched.replace(old_rem, new_rem, 1)

    # 6. Expand DATA_DISCIPLINE_RE, VIDEO_DISCIPLINE_RE, and REQUIREMENTS_HINTS
    old_dd = 'r"python|sql|quantitative|daten|bi\\b|intelligence)\\b"'
    new_dd = 'r"python|sql|quantitative|daten|datos|dati|dados|donn[eé]es|cient[ií]fic\\w*|cientista|bi\\b|intelligence)\\b"'
    assert old_dd in patched, "Could not locate DATA_DISCIPLINE_RE anchor"
    patched = patched.replace(old_dd, new_dd, 1)

    old_vd_tail = 'tagging|coding|set[- ]?piece)\\b"'
    new_vd_tail = (
        'tagging|coding|set[- ]?piece|'
        'v[ií]deo|analista\\s+(?:t[aá]ctic\\w*|tattic\\w*|de\\s+jogo|de\\s+partido|de\\s+rendimiento|de\\s+desempenho)|'
        'an[aá]lise\\s+de\\s+jogo|analisi\\s+tattica)\\b"'
    )
    assert old_vd_tail in patched, "Could not locate VIDEO_DISCIPLINE_RE tail anchor"
    patched = patched.replace(old_vd_tail, new_vd_tail, 1)

    old_req_fr = '    "French": r"\\bfrench\\b|\\bfran[cç]ais\\b|\\bd[eé]pistage|\\banalyste\\s+vid",'
    new_req_fr = (
        '    "French": r"\\bfrench\\b|\\bfran[cç]ais\\b|\\bd[eé]pistage|\\banalyste\\s+vid|\\bstagiaire",\n'
        '    "Spanish": r"\\bspanish\\b|\\bespa[nñ]ol\\b|\\bojeador|\\bcaptaci[oó]n|\\banalista\\s+(?:t[aá]ctico|de\\s+v[ií]deo|de\\s+datos)",\n'
        '    "Italian": r"\\bitalian\\b|\\bitaliano\\b|\\bosservatore|\\banalisi\\s+tattica|\\btirocinio",\n'
        '    "Portuguese": r"\\bportuguese\\b|\\bportugu[eê]s\\b|\\bolheiro|\\bprospec[cç][aã]o|\\ban[aá]lise\\s+de\\s+jogo|\\best[aá]gio",'
    )
    assert old_req_fr in patched, "Could not locate REQUIREMENTS_HINTS French anchor"
    patched = patched.replace(old_req_fr, new_req_fr, 1)

    # 7. Add cross-brand exclusion guard in apply_company_filter (fixes Seattle Sounders vs Reign FC dup)
    old_filter_loop = """    filtered: list[RawListing] = []
    for item in listings:
        haystack = f"{item.company} {item.title} {item.summary} {item.url}".lower()
        if any(n in haystack for n in needles):
            filtered.append(item)
    return filtered"""

    new_filter_loop = """    CROSS_BRAND_EXCLUSIONS = {
        "seattle_sounders_fc": ("reign fc", "seattle reign"),
        "seattle_reign_fc": ("sounders fc", "seattle sounders"),
        "orlando_city_sc": ("orlando pride",),
        "orlando_pride": ("orlando city b",),
    }
    exclusions = CROSS_BRAND_EXCLUSIONS.get(club["club_id"], ())

    filtered: list[RawListing] = []
    for item in listings:
        title_low = (item.title or "").lower()
        if exclusions and any(ex in title_low for ex in exclusions):
            continue
        haystack = f"{item.company} {item.title} {item.summary} {item.url}".lower()
        if any(n in haystack for n in needles):
            filtered.append(item)
    return filtered"""

    assert old_filter_loop in patched, "Could not locate apply_company_filter loop anchor"
    patched = patched.replace(old_filter_loop, new_filter_loop, 1)

    backup = target.with_name(target.name + ".pre_batch_b.bak")
    if not backup.exists():
        shutil.copyfile(target, backup)
        print(f"Created backup: {backup}")

    target.write_text(patched.replace("\n", eol), encoding="utf-8")
    py_compile.compile(str(target), doraise=True)
    print(f"Successfully patched and syntax-verified: {target}")


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else SCRAPER_PATH
    patch_scraper(p)
