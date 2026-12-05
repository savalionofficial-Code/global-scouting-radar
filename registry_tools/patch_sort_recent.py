#!/usr/bin/env python3
"""
Surgical patcher for frontend/global-scouting-map.html
Adds optional "Sort: Most Recently Posted" to #sortSelect + freshness badges.

Behavior:
  - Keeps "Sort: Urgent Deadline" as the default startup sort.
  - Adds optional <option value="recent">Sort: Most Recently Posted</option> in #sortSelect.
  - Sorts dated live roles by first_seen_utc DESC (fallback: days_open ASC),
    placing undated curated pathways cleanly below dated listings.
  - Displays freshness badges ("New today", "1d ago", "4d ago", etc.) on full-map
    opportunity cards and highlights fresh/recent timestamps on the compact mini-map widget.
  - Creates frontend/global-scouting-map.html.sort.bak before writing.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = PROJECT_ROOT / "frontend" / "global-scouting-map.html"

OLD_OPTION = '            <option value="deadline">Sort: Urgent Deadline</option>'
NEW_OPTIONS = (
    '            <option value="deadline">Sort: Urgent Deadline</option>\n'
    '            <option value="recent">Sort: Most Recently Posted</option>'
)

OLD_DAYS_UNTIL = """function daysUntil(deadline) {
  if (!deadline) return null;
  const d = new Date(deadline + "T23:59:59Z");
  if (isNaN(d)) return null;
  return Math.ceil((d - new Date()) / 86400000);
}"""

NEW_DAYS_UNTIL = """function daysUntil(deadline) {
  if (!deadline) return null;
  const d = new Date(deadline + "T23:59:59Z");
  if (isNaN(d)) return null;
  return Math.ceil((d - new Date()) / 86400000);
}

function firstSeenMs(o) {
  const raw = o.first_seen_utc || o.firstSeenUtc || o.posted_utc || o.postedAt;
  if (raw) {
    const ts = Date.parse(raw);
    if (!isNaN(ts)) return ts;
  }
  if (typeof o.days_open === "number" && !isNaN(o.days_open)) {
    return Date.now() - Math.max(0, o.days_open) * 86400000;
  }
  return null;
}

function freshnessBadge(o, compact = false) {
  const ts = firstSeenMs(o);
  if (ts === null) return "";
  const ageHrs = Math.max(0, (Date.now() - ts) / 3600000);
  const ageDays = Math.floor(ageHrs / 24);
  let label;
  if (ageHrs < 24) {
    label = compact ? "NEW" : "New today";
  } else if (ageDays === 1) {
    label = compact ? "1d ago" : "Posted 1d ago";
  } else {
    label = compact ? `${ageDays}d ago` : `Posted ${ageDays}d ago`;
  }
  if (ageHrs < 48) {
    return `<span class="badge" style="background:rgba(16,185,129,0.16);color:#34d399;border-color:rgba(16,185,129,0.4)">${label}</span>`;
  }
  return `<span class="badge" style="color:#c4b5fd;border-color:rgba(124,58,237,0.4)">${label}</span>`;
}"""

OLD_SORT = """  list.sort((a, b) => {
    if (state.sortBy === "match") {
      const ma = state.matchesById.get(a.id)?.fit_score ?? -1;
      const mb = state.matchesById.get(b.id)?.fit_score ?? -1;
      if (mb !== ma) return mb - ma;
    }
    if (state.sortBy === "org") return a.org.localeCompare(b.org);
    if (state.sortBy === "track") return normalizeTrack(a).localeCompare(normalizeTrack(b));
    const da = daysUntil(a.deadline) ?? 9999;
    const db = daysUntil(b.deadline) ?? 9999;
    return da - db;
  });"""

NEW_SORT = """  list.sort((a, b) => {
    if (state.sortBy === "recent") {
      const ta = firstSeenMs(a);
      const tb = firstSeenMs(b);
      if (ta !== null && tb === null) return -1;
      if (ta === null && tb !== null) return 1;
      if (ta !== null && tb !== null && tb !== ta) return tb - ta;
      const oa = typeof a.days_open === "number" ? a.days_open : 9999;
      const ob = typeof b.days_open === "number" ? b.days_open : 9999;
      if (oa !== ob) return oa - ob;
      return a.org.localeCompare(b.org);
    }
    if (state.sortBy === "match") {
      const ma = state.matchesById.get(a.id)?.fit_score ?? -1;
      const mb = state.matchesById.get(b.id)?.fit_score ?? -1;
      if (mb !== ma) return mb - ma;
    }
    if (state.sortBy === "org") return a.org.localeCompare(b.org);
    if (state.sortBy === "track") return normalizeTrack(a).localeCompare(normalizeTrack(b));
    const da = daysUntil(a.deadline) ?? 9999;
    const db = daysUntil(b.deadline) ?? 9999;
    return da - db;
  });"""

OLD_CARD_DL = '      const dlBadge = dl !== null && dl >= 0 ? `<span class="badge badge-warn">${dl}d left</span>` : "";'
NEW_CARD_DL = (
    '      const dlBadge = dl !== null && dl >= 0 ? `<span class="badge badge-warn">${dl}d left</span>` : "";\n'
    '      const postedBadge = freshnessBadge(o, false);'
)

OLD_CARD_BADGES = """            <span class="badge">${o.competition}</span>
            ${dlBadge}"""
NEW_CARD_BADGES = """            <span class="badge">${o.competition}</span>
            ${postedBadge}
            ${dlBadge}"""

OLD_WIDGET_BADGE = '      <span class="badge">${o.workMode}</span>'
NEW_WIDGET_BADGE = '      ${(state.sortBy === "recent" || (firstSeenMs(o) !== null && (Date.now() - firstSeenMs(o)) < 172800000)) ? (freshnessBadge(o, true) || `<span class="badge">${o.workMode}</span>`) : `<span class="badge">${o.workMode}</span>`}'


def patch_html(target: Path) -> None:
    if not target.exists():
        print(f"[Error] Could not find {target}", file=sys.stderr)
        sys.exit(1)

    raw = target.read_text(encoding="utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    norm = raw.replace("\r\n", "\n")

    if 'value="recent"' in norm and "function firstSeenMs" in norm:
        print(f"Already patched: {target} already has 'Sort: Most Recently Posted'.")
        return

    replacements = [
        ("sortSelect option", OLD_OPTION, NEW_OPTIONS),
        ("firstSeenMs + freshnessBadge helpers", OLD_DAYS_UNTIL, NEW_DAYS_UNTIL),
        ("recent sort comparator", OLD_SORT, NEW_SORT),
        ("card postedBadge var", OLD_CARD_DL, NEW_CARD_DL),
        ("card postedBadge render", OLD_CARD_BADGES, NEW_CARD_BADGES),
    ]

    patched = norm
    for label, old, new in replacements:
        if old not in patched:
            print(f"[Error] Could not locate anchor '{label}' in {target}", file=sys.stderr)
            sys.exit(2)
        patched = patched.replace(old, new, 1)

    # Update compact widget feed badge only inside the widgetFeed section
    wf_idx = patched.find('const wfeed = document.getElementById("widgetFeed");')
    if wf_idx != -1:
        wf_tail = patched[wf_idx:]
        if OLD_WIDGET_BADGE in wf_tail:
            patched = patched[:wf_idx] + wf_tail.replace(OLD_WIDGET_BADGE, NEW_WIDGET_BADGE, 1)

    backup = target.with_name(target.name + ".sort.bak")
    if not backup.exists():
        shutil.copyfile(target, backup)
        print(f"Created backup: {backup}")

    target.write_text(patched.replace("\n", eol), encoding="utf-8")
    print(f"Successfully patched: {target}")
    print("  + Added optional 'Sort: Most Recently Posted' to #sortSelect (default remains Urgent Deadline)")
    print("  + Added first_seen_utc DESC / days_open ASC sorting with undated curated roles placed after dated roles")
    print("  + Added freshness badges ('New today', 'Posted Xd ago') to map cards and compact desktop widget")


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else HTML_PATH
    patch_html(p)
