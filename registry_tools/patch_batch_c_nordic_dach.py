#!/usr/bin/env python3
"""
Global Scouting Radar — Batch C Nordic (SV/DA) & DACH Classifier Patcher
========================================================================
Surgically upgrades registry_tools/direct_scraper.py with:
  1. Swedish (SV) and Danish (DA) scouting, video analysis, and football data
     role regex patterns across STRONG_POSITIVE_RE, DATA_ROLE_RE,
     FOOTBALL_CONTEXT_RE, INTERN_RE, VOLUNTEER_RE, REMOTE_RE,
     DATA_DISCIPLINE_RE, VIDEO_DISCIPLINE_RE, and REQUIREMENTS_HINTS.
  2. Expanded DACH & Nordic stadium/commercial negative exclusions
     (greenkeeper, platzwart, ordnungsdienst, fahrdienst, publikvärd,
     kioskpersonal, bogholder, etc.) to prevent false positives on 2. Bundesliga,
     Swiss Super League, Allsvenskan, and Superliga portals.

Creates registry_tools/direct_scraper.py.pre_batch_c.bak before writing.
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

    if "kampanalytiker" in norm and "matchanalytiker" in norm and '"Swedish":' in norm:
        print(f"Already patched: {target} already has Batch C Nordic (SV/DA) & DACH classifier.")
        return

    patched = norm

    # 1. Expand STRONG_POSITIVE_RE with SV / DA scouting & analysis terms
    old_pos_end = '    r"an[aá]lise\\s+(?:de\\s+jogo|t[aá]tica|de\\s+v[ií]deo|de\\s+desempenho)|observa[cç][aã]o\\s+e\\s+an[aá]lise"'
    new_pos_end = (
        '    r"an[aá]lise\\s+(?:de\\s+jogo|t[aá]tica|de\\s+v[ií]deo|de\\s+desempenho)|observa[cç][aã]o\\s+e\\s+an[aá]lise|"\n'
        '    r"chefsscout\\w*|talangscout\\w*|ungdomsscout\\w*|spelarscout\\w*|fodboldscout\\w*|talentscout\\w*|"\n'
        '    r"matchanalytiker\\w*|videoanalytiker\\w*|kampanalytiker\\w*|fotbollsanalytiker\\w*|fodboldanalytiker\\w*|"\n'
        '    r"prestationsanalytiker\\w*|taktisk\\s+analytiker\\w*|matchanalys\\w*|videoanalys\\w*|"\n'
        '    r"spelarrekrytering|spillerrekruttering|head\\s+of\\s+performance\\s+services"'
    )
    assert old_pos_end in patched, "Could not locate STRONG_POSITIVE_RE Batch B end anchor"
    patched = patched.replace(old_pos_end, new_pos_end, 1)

    # 2. Expand DATA_ROLE_RE with SV / DA data terms
    old_data_end = '    r"stagiaire\\s+data|ing[eé]nieur\\s+data"'
    new_data_end = (
        '    r"stagiaire\\s+data|ing[eé]nieur\\s+data|"\n'
        '    r"dataanalytiker\\w*|datavetare|maskininl[äa]rning"'
    )
    assert old_data_end in patched, "Could not locate DATA_ROLE_RE Batch B end anchor"
    patched = patched.replace(old_data_end, new_data_end, 1)

    # 3. Expand NEGATIVE_EXCLUDE_RE with DACH & Nordic stadium/commercial noise
    old_neg_end = '    r"bilheteira|limpeza|seguran[cç]a|cozinheiro|loja|contabilidade|rececionista|manuten[cç][aã]o|armaz[eé]m|"'
    new_neg_end = (
        '    r"bilheteira|limpeza|seguran[cç]a|cozinheiro|loja|contabilidade|rececionista|manuten[cç][aã]o|armaz[eé]m|"\n'
        '    r"greenkeeper|platzwart|rasenpflege|ordnungsdienst|stadionordner|fahrdienst|buchhalter|sachbearbeiter|kassendienst|fu[sß]ballschule|"\n'
        '    r"publikv[äa]rd\\w*|kioskpersonal|evenemangspersonal|matchdagspersonal|fysioterapeut|vaktm[äa]stare|ordningsvakt|"\n'
        '    r"reng[øo]ring|bogholder\\w*|kommunikation|l[øo]n\\w*|k[øo]kken|billet\\w*|"'
    )
    assert old_neg_end in patched, "Could not locate NEGATIVE_EXCLUDE_RE Batch B anchor"
    patched = patched.replace(old_neg_end, new_neg_end, 1)

    # 4. Expand FOOTBALL_CONTEXT_RE with SV / DA football terms
    old_ctx_tail = 'centre\\s+de\\s+formation)\\b"'
    new_ctx_tail = 'centre\\s+de\\s+formation|fotboll|fodbold|akademi|allsvenskan|superliga|herrlag|damlag|f[øo]rstehold)\\b"'
    assert old_ctx_tail in patched, "Could not locate FOOTBALL_CONTEXT_RE Batch B tail anchor"
    patched = patched.replace(old_ctx_tail, new_ctx_tail, 1)

    # 5. Expand INTERN_RE, VOLUNTEER_RE, REMOTE_RE with SV / DA terms
    old_int_tail = 'msc\\s+placement)\\b"'
    new_int_tail = 'msc\\s+placement|studentermedhj[æa]lper|studiejob|examensarbete|exjobb)\\b"'
    assert old_int_tail in patched, "Could not locate INTERN_RE tail anchor"
    patched = patched.replace(old_int_tail, new_int_tail, 1)

    old_vol_tail = 'volunt[aá]rio\\w*)\\b"'
    new_vol_tail = 'volunt[aá]rio\\w*|frivillig\\w*|ideell\\w*|volont[äa]r\\w*)\\b"'
    assert old_vol_tail in patched, "Could not locate VOLUNTEER_RE Batch B tail anchor"
    patched = patched.replace(old_vol_tail, new_vol_tail, 1)

    old_rem_tail = 'teletrabalho)\\b"'
    new_rem_tail = 'teletrabalho|distans\\w*|hjemmearbejd\\w*)\\b"'
    assert old_rem_tail in patched, "Could not locate REMOTE_RE Batch B tail anchor"
    patched = patched.replace(old_rem_tail, new_rem_tail, 1)

    # 6. Expand DATA_DISCIPLINE_RE, VIDEO_DISCIPLINE_RE, and REQUIREMENTS_HINTS
    old_dd_tail = 'bi\\b|intelligence)\\b"'
    new_dd_tail = 'bi\\b|intelligence|dataanalytik\\w*|datavet\\w*)\\b"'
    assert old_dd_tail in patched, "Could not locate DATA_DISCIPLINE_RE tail anchor"
    patched = patched.replace(old_dd_tail, new_dd_tail, 1)

    old_vd_tail = 'analisi\\s+tattica)\\b"'
    new_vd_tail = (
        'analisi\\s+tattica|'
        'videoanalytik\\w*|matchanalytik\\w*|kampanalytik\\w*|videoanalys\\w*|matchanalys\\w*|taktisk\\s+analytik\\w*)\\b"'
    )
    assert old_vd_tail in patched, "Could not locate VIDEO_DISCIPLINE_RE Batch B tail anchor"
    patched = patched.replace(old_vd_tail, new_vd_tail, 1)

    old_req_pt = '    "Portuguese": r"\\bportuguese\\b|\\bportugu[eê]s\\b|\\bolheiro|\\bprospec[cç][aã]o|\\ban[aá]lise\\s+de\\s+jogo|\\best[aá]gio",'
    new_req_pt = (
        '    "Portuguese": r"\\bportuguese\\b|\\bportugu[eê]s\\b|\\bolheiro|\\bprospec[cç][aã]o|\\ban[aá]lise\\s+de\\s+jogo|\\best[aá]gio",\n'
        '    "Swedish": r"\\bswedish\\b|\\bsvenska\\b|\\bmatchanalytiker|\\bvideoanalytiker|\\btalangscout|\\bfotboll",\n'
        '    "Danish": r"\\bdanish\\b|\\bdansk\\b|\\bkampanalytiker|\\bfodboldscout|\\bfodbold|\\bstudentermedhj[æa]lper",'
    )
    assert old_req_pt in patched, "Could not locate REQUIREMENTS_HINTS Portuguese anchor"
    patched = patched.replace(old_req_pt, new_req_pt, 1)

    backup = target.with_name(target.name + ".pre_batch_c.bak")
    if not backup.exists():
        shutil.copyfile(target, backup)
        print(f"Created backup: {backup}")

    target.write_text(patched.replace("\n", eol), encoding="utf-8")
    py_compile.compile(str(target), doraise=True)
    print(f"Successfully patched and syntax-verified: {target}")


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else SCRAPER_PATH
    patch_scraper(p)
