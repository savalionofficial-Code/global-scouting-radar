#!/usr/bin/env python3
"""
Surgical patcher for backend/pipeline.py (Atomic Reload + .npz Embedding Cache v3.0)
====================================================================================
Upgrades backend/pipeline.py with:
  1. Persistent .npz Embedding Cache (data/opp_embeddings_cache.npz):
     - Hashes (model_name, tactical_txt, technical_txt, env_txt) per opportunity.
     - Reuses cached BAAI/bge-m3 facet vectors across restarts and reloads.
     - Only encodes NEW or CHANGED roles (cuts /reload from ~32s to <1s).
     - Writes cache atomically via temp file + os.replace().
  2. Atomic Index Swap (Zero Mid-Reload HTTP 500s):
     - Builds new_opportunities, new_vecs, new_signals, and new_bm25 into local
       variables BEFORE acquiring self._get_index_lock().
     - Swaps all 6 index attributes together under the lock.
     - Snapshots all 6 attributes at the start of match_profile() so concurrent
       /cv/match requests never index mismatched array lengths.

Creates backend/pipeline.py.v2.bak before modifying anything.
"""

from __future__ import annotations

import py_compile
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PIPELINE_PATH = PROJECT_ROOT / "backend" / "pipeline.py"

OLD_LOAD_START = "    def load_opportunities(self, json_path: Path) -> int:"
OLD_LOAD_END = "        return len(self.opportunities)"

NEW_LOAD_BLOCK = r"""    def _get_index_lock(self):
        import threading as _threading
        lock = getattr(self, "_index_lock", None)
        if lock is None:
            lock = _threading.RLock()
            self._index_lock = lock
        return lock

    def _load_embedding_cache(self, cache_path: Path) -> dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]:
        if not cache_path.exists():
            return {}
        try:
            with np.load(str(cache_path), allow_pickle=False) as data:
                keys = data["keys"]
                tac = data["tac"]
                tech = data["tech"]
                env = data["env"]
            if len(keys) != len(tac) or len(keys) != len(tech) or len(keys) != len(env):
                return {}
            return {
                str(keys[i]): (tac[i], tech[i], env[i])
                for i in range(len(keys))
            }
        except Exception:
            return {}

    def _save_embedding_cache(
        self,
        cache_path: Path,
        cache_map: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]],
    ) -> None:
        if not cache_map:
            return
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            keys_arr = np.array(list(cache_map.keys()), dtype="<U64")
            tac_arr = np.stack([v[0] for v in cache_map.values()]).astype(np.float32)
            tech_arr = np.stack([v[1] for v in cache_map.values()]).astype(np.float32)
            env_arr = np.stack([v[2] for v in cache_map.values()]).astype(np.float32)
            tmp_path = cache_path.with_name(cache_path.stem + ".tmp.npz")
            np.savez(str(tmp_path), keys=keys_arr, tac=tac_arr, tech=tech_arr, env=env_arr)
            os.replace(str(tmp_path), str(cache_path))
        except Exception as exc:
            print(f"[Cache Warn] Could not save embedding cache {cache_path}: {exc}")

    def load_opportunities(self, json_path: Path) -> int:
        import hashlib as _hashlib
        import time as _time

        t0 = _time.perf_counter()
        if not json_path.exists():
            with self._get_index_lock():
                self.opportunities = []
                self.opp_extracted_signals = []
                self.bm25 = None
            return 0

        payload = json.loads(json_path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            raw_list = payload.get("opportunities") or payload.get("items") or payload.get("data") or []
        elif isinstance(payload, list):
            raw_list = payload
        else:
            raw_list = []

        new_opportunities = [
            normalize_opportunity(item, idx)
            for idx, item in enumerate(raw_list)
            if isinstance(item, dict)
        ]

        if not new_opportunities:
            with self._get_index_lock():
                self.opportunities = []
                self.opp_extracted_signals = []
                self.bm25 = None
            return 0

        tactical_texts, technical_texts, env_texts, bm25_tokens = [], [], [], []
        new_signals: list[set[str]] = []
        cache_keys: list[str] = []
        model_id = getattr(self, "model_name", "BAAI/bge-m3")

        for opp in new_opportunities:
            tac, tech, env, full_doc = self._opportunity_facets(opp)
            tactical_texts.append(tac)
            technical_texts.append(tech)
            env_texts.append(env)
            bm25_tokens.append(tokenize(full_doc))

            h = _hashlib.sha256(f"{model_id}|{tac}|{tech}|{env}".encode("utf-8")).hexdigest()[:24]
            cache_keys.append(h)

            signals = set(
                _match_taxonomy(full_doc, TECH_STACK_TAXONOMY)
                + _match_taxonomy(full_doc, CERTIFICATIONS_TAXONOMY)
                + _match_taxonomy(full_doc, DISCIPLINES_TAXONOMY)
                + _match_taxonomy(full_doc, LEAGUES_TAXONOMY)
            )
            new_signals.append(signals)

        # Load persistent .npz cache and delta-encode only missing/changed roles
        cache_path = json_path.parent / "opp_embeddings_cache.npz"
        cache_map = self._load_embedding_cache(cache_path)

        miss_indices = [i for i, k in enumerate(cache_keys) if k not in cache_map]
        hits = len(cache_keys) - len(miss_indices)

        if miss_indices:
            miss_tac = self._encode([tactical_texts[i] for i in miss_indices])
            miss_tech = self._encode([technical_texts[i] for i in miss_indices])
            miss_env = self._encode([env_texts[i] for i in miss_indices])
            for pos, orig_i in enumerate(miss_indices):
                cache_map[cache_keys[orig_i]] = (miss_tac[pos], miss_tech[pos], miss_env[pos])
            # Keep cache bounded to active keys so deleted roles don't bloat disk
            active_cache = {k: cache_map[k] for k in dict.fromkeys(cache_keys)}
            self._save_embedding_cache(cache_path, active_cache)

        new_tac_vecs = np.stack([cache_map[k][0] for k in cache_keys]).astype(np.float32)
        new_tech_vecs = np.stack([cache_map[k][1] for k in cache_keys]).astype(np.float32)
        new_env_vecs = np.stack([cache_map[k][2] for k in cache_keys]).astype(np.float32)
        new_bm25 = BM25Okapi(bm25_tokens)

        # Atomic swap under lock so concurrent /match requests never see mismatched arrays
        with self._get_index_lock():
            self.opportunities = new_opportunities
            self.opp_extracted_signals = new_signals
            self.opp_tactical_vecs = new_tac_vecs
            self.opp_technical_vecs = new_tech_vecs
            self.opp_env_vecs = new_env_vecs
            self.bm25 = new_bm25

        elapsed_ms = int((_time.perf_counter() - t0) * 1000)
        print(
            f"[Index Cache] {len(new_opportunities)} opportunities ready in {elapsed_ms} ms "
            f"(cache_hits={hits}, encoded={len(miss_indices)}, file={cache_path.name})"
        )
        return len(new_opportunities)"""

OLD_MATCH_HEAD = """    def match_profile(
        self, profile: ScoutingProfile, filters: MatchFilters
    ) -> tuple[int, list[MatchResult]]:
        if not self.opportunities or self.bm25 is None:
            return 0, []

        candidate_indices = [
            i for i, opp in enumerate(self.opportunities)
            if self._passes_hard_filters(opp, filters)
        ]"""

NEW_MATCH_HEAD = """    def match_profile(
        self, profile: ScoutingProfile, filters: MatchFilters
    ) -> tuple[int, list[MatchResult]]:
        # Snapshot index atomically so concurrent reloads cannot cause IndexError
        with self._get_index_lock():
            opportunities = self.opportunities
            bm25 = self.bm25
            opp_tactical_vecs = getattr(self, "opp_tactical_vecs", None)
            opp_technical_vecs = getattr(self, "opp_technical_vecs", None)
            opp_env_vecs = getattr(self, "opp_env_vecs", None)
            opp_extracted_signals = getattr(self, "opp_extracted_signals", [])

        if not opportunities or bm25 is None or opp_tactical_vecs is None:
            return 0, []

        candidate_indices = [
            i for i, opp in enumerate(opportunities)
            if self._passes_hard_filters(opp, filters)
        ]"""


def patch_pipeline(target: Path) -> None:
    if not target.exists():
        print(f"[Error] Could not find {target}", file=sys.stderr)
        sys.exit(1)

    src = target.read_text(encoding="utf-8")
    norm = src.replace("\r\n", "\n")

    if "_load_embedding_cache" in norm and "_get_index_lock" in norm:
        print(f"Already patched: {target} already has Atomic Reload + .npz Embedding Cache v3.0.")
        return

    # 1. Replace load_opportunities
    i1 = norm.find(OLD_LOAD_START)
    i2 = norm.find(OLD_LOAD_END, i1) if i1 != -1 else -1
    if i1 == -1 or i2 == -1:
        print("[Error] Could not locate load_opportunities anchor in backend/pipeline.py.", file=sys.stderr)
        sys.exit(2)
    patched = norm[:i1] + NEW_LOAD_BLOCK + norm[i2 + len(OLD_LOAD_END):]

    # 2. Snapshot index at top of match_profile and swap self.<index_attr> references inside match_profile
    m1 = patched.find(OLD_MATCH_HEAD)
    if m1 == -1:
        print("[Error] Could not locate match_profile anchor in backend/pipeline.py.", file=sys.stderr)
        sys.exit(2)

    prefix = patched[:m1]
    match_body = patched[m1:]
    match_body = match_body.replace(OLD_MATCH_HEAD, NEW_MATCH_HEAD, 1)

    # Replace remaining self.<attr> references inside match_profile with local snapshots
    snap_end = match_body.find("candidate_indices = [")
    before_snap = match_body[:snap_end]
    after_snap = match_body[snap_end:]
    for old_ref, new_ref in (
        ("self.opp_tactical_vecs", "opp_tactical_vecs"),
        ("self.opp_technical_vecs", "opp_technical_vecs"),
        ("self.opp_env_vecs", "opp_env_vecs"),
        ("self.bm25", "bm25"),
        ("self.opportunities", "opportunities"),
        ("self.opp_extracted_signals", "opp_extracted_signals"),
    ):
        after_snap = after_snap.replace(old_ref, new_ref)

    patched = prefix + before_snap + after_snap

    backup = target.with_name(target.name + ".v2.bak")
    if not backup.exists():
        shutil.copyfile(target, backup)
        print(f"Created backup: {backup}")

    target.write_text(patched, encoding="utf-8")
    py_compile.compile(str(target), doraise=True)
    print(f"Successfully patched and syntax-verified: {target}")


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else PIPELINE_PATH
    patch_pipeline(p)
