/* ============================================================================
 * Global Scouting Radar -- Unified Local State Store (frontend/state-store.js)
 * Single write-through state layer unifying localStorage (Web/PWA) and
 * %APPDATA%\GlobalScoutingRadar\user_store.json (Windows Desktop / pywebview).
 * ============================================================================ */
(function () {
  "use strict";

  if (window.GSRStore) return;

  const MANAGED_KEYS = [
    "gsr_app_crm_v1",
    "gsr_commute_home_v1",
    "gsr_home_coords",
    "gsr_coverage_summary_url_v2",
    "gsr_feed_url",
    "gsr_api_url",
    "gsr_compare_ids_v1",
    "gsr_compare_offers_v1",
    "gsr_candidate_profile_v1",
    "gsr_apply_priority_v1",
    "gsr_ppp_prefs_v1",
    "gsr_household_mode_v1",
    "gsr_stack_lang_filter_v1",
    "gsr_suitability_gates_v2",
    "gsr_display_prefs_v1",
    "gsr_urgency_filter_v1",
    "gsr_workspace_prefs_v1",
    "gsr_skill_pathways_v1",
    "gsr_motion_prefs_v1",
    "gsr_basemap_v1",
    "gsr_toolbar_layout_v1"
  ];
  const MANAGED_SET = new Set(MANAGED_KEYS);

  const WINDOW_SOURCE = /widget\.html/i.test(String(window.location && window.location.pathname || ""))
    ? "widget"
    : "main";

  const proto = (typeof Storage !== "undefined" && Storage.prototype) ? Storage.prototype : null;
  const origGetItem = proto ? proto.getItem : null;
  const origSetItem = proto ? proto.setItem : null;
  const origRemoveItem = proto ? proto.removeItem : null;

  let isApplyingRemote = false;
  let hydrated = false;
  let pendingPatch = {};
  let pendingDeletes = new Set();
  let flushTimer = null;
  const listeners = new Map();

  function rawGet(key) {
    try {
      if (origGetItem) return origGetItem.call(window.localStorage, key);
      return window.localStorage.getItem(key);
    } catch (_) {
      return null;
    }
  }

  function rawSet(key, strVal) {
    try {
      if (origSetItem) origSetItem.call(window.localStorage, key, strVal);
      else window.localStorage.setItem(key, strVal);
    } catch (_) {}
  }

  function rawRemove(key) {
    try {
      if (origRemoveItem) origRemoveItem.call(window.localStorage, key);
      else window.localStorage.removeItem(key);
    } catch (_) {}
  }

  function decodeValue(raw) {
    if (raw == null) return null;
    const s = String(raw);
    const trimmed = s.trim();
    if ((trimmed.startsWith("{") && trimmed.endsWith("}")) || (trimmed.startsWith("[") && trimmed.endsWith("]"))) {
      try {
        return JSON.parse(trimmed);
      } catch (_) {}
    }
    return s;
  }

  function encodeValue(val) {
    if (typeof val === "string") return val;
    return JSON.stringify(val);
  }

  function notifyListeners(key, value, origin) {
    const cbs = [];
    if (listeners.has(key)) listeners.get(key).forEach((fn) => cbs.push(fn));
    if (listeners.has("*")) listeners.get("*").forEach((fn) => cbs.push(fn));
    cbs.forEach((fn) => {
      try { fn(value, key, origin); } catch (_) {}
    });
  }

  function hasPywebviewStoreApi() {
    return Boolean(
      window.pywebview &&
      window.pywebview.api &&
      typeof window.pywebview.api.patch_user_store === "function"
    );
  }

  function isLocalhostHttp() {
    try {
      const h = String(window.location && window.location.hostname || "");
      return h === "127.0.0.1" || h === "localhost";
    } catch (_) {
      return false;
    }
  }

  function flushPendingToBackend() {
    flushTimer = null;
    const patchKeys = Object.keys(pendingPatch);
    const delKeys = Array.from(pendingDeletes);
    if (!patchKeys.length && !delKeys.length) return Promise.resolve({ ok: true, noop: true });

    const patchPayload = pendingPatch;
    pendingPatch = {};
    pendingDeletes = new Set();

    if (hasPywebviewStoreApi()) {
      try {
        return Promise.resolve(
          window.pywebview.api.patch_user_store(patchPayload, delKeys, WINDOW_SOURCE)
        ).catch(() => ({ ok: false }));
      } catch (_) {
        return Promise.resolve({ ok: false });
      }
    }

    if (isLocalhostHttp() && typeof window.fetch === "function") {
      return window.fetch("/api/v1/user-store", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ patch: patchPayload, delete: delKeys, source: WINDOW_SOURCE })
      }).then((r) => (r.ok ? r.json() : { ok: false })).catch(() => ({ ok: false }));
    }

    return Promise.resolve({ ok: true, localOnly: true });
  }

  function scheduleFlush() {
    if (flushTimer !== null) return;
    flushTimer = setTimeout(flushPendingToBackend, 35);
  }

  function queueManagedWrite(key, rawStr) {
    if (!MANAGED_SET.has(key) || isApplyingRemote) return;
    pendingDeletes.delete(key);
    pendingPatch[key] = decodeValue(rawStr);
    scheduleFlush();
    notifyListeners(key, pendingPatch[key], "local");
  }

  function queueManagedDelete(key) {
    if (!MANAGED_SET.has(key) || isApplyingRemote) return;
    delete pendingPatch[key];
    pendingDeletes.add(key);
    scheduleFlush();
    notifyListeners(key, null, "local");
  }

  if (proto && origSetItem && origRemoveItem && !proto.__gsrUnifiedHooked) {
    proto.__gsrUnifiedHooked = true;
    proto.setItem = function (k, v) {
      const keyStr = String(k);
      const valStr = String(v);
      origSetItem.call(this, keyStr, valStr);
      if (this === window.localStorage) {
        queueManagedWrite(keyStr, valStr);
      }
    };
    proto.removeItem = function (k) {
      const keyStr = String(k);
      origRemoveItem.call(this, keyStr);
      if (this === window.localStorage) {
        queueManagedDelete(keyStr);
      }
    };
  }

  function applyRemoteChanges(patchObj, deleteList, originTag) {
    const changedKeys = [];
    const patch = (patchObj && typeof patchObj === "object") ? patchObj : {};
    const dels = Array.isArray(deleteList) ? deleteList : [];

    isApplyingRemote = true;
    try {
      Object.keys(patch).forEach((k) => {
        if (!MANAGED_SET.has(k)) return;
        const nextStr = encodeValue(patch[k]);
        const prevStr = rawGet(k);
        if (prevStr !== nextStr) {
          rawSet(k, nextStr);
          changedKeys.push(k);
        }
      });
      dels.forEach((k) => {
        if (!MANAGED_SET.has(k)) return;
        if (rawGet(k) !== null) {
          rawRemove(k);
          changedKeys.push(k);
        }
      });
    } finally {
      isApplyingRemote = false;
    }

    if (!changedKeys.length) return changedKeys;

    changedKeys.forEach((k) => {
      const decoded = decodeValue(rawGet(k));
      notifyListeners(k, decoded, originTag || "remote");
      try {
        window.dispatchEvent(new StorageEvent("storage", { key: k, newValue: rawGet(k) }));
      } catch (_) {}
    });

    if (changedKeys.includes("gsr_app_crm_v1")) {
      try {
        window.dispatchEvent(new CustomEvent("gsr-crm-external-sync", { detail: { source: originTag || "store" } }));
      } catch (_) {}
    }
    if (changedKeys.includes("gsr_display_prefs_v1") && window.GSRThemeEngine && typeof window.GSRThemeEngine.applyPrefs === "function") {
      try {
        const dp = decodeValue(rawGet("gsr_display_prefs_v1"));
        if (dp && typeof dp === "object") window.GSRThemeEngine.applyPrefs(dp, { persistLocal: false });
      } catch (_) {}
    }
    try {
      window.dispatchEvent(new CustomEvent("gsr-store-updated", { detail: { keys: changedKeys, origin: originTag || "remote" } }));
    } catch (_) {}

    return changedKeys;
  }

  function fetchBackendStore() {
    if (window.pywebview && window.pywebview.api && typeof window.pywebview.api.get_user_store === "function") {
      try {
        return Promise.resolve(window.pywebview.api.get_user_store()).catch(() => null);
      } catch (_) {
        return Promise.resolve(null);
      }
    }
    if (isLocalhostHttp() && typeof window.fetch === "function") {
      return window.fetch("/api/v1/user-store?t=" + Date.now(), { cache: "no-store" })
        .then((r) => (r.ok ? r.json() : null))
        .catch(() => null);
    }
    return Promise.resolve(null);
  }

  function sendSeedToBackend(seedMap) {
    if (!seedMap || !Object.keys(seedMap).length) return Promise.resolve({ ok: true, seeded: 0 });
    if (window.pywebview && window.pywebview.api && typeof window.pywebview.api.seed_user_store === "function") {
      try {
        return Promise.resolve(window.pywebview.api.seed_user_store(seedMap, WINDOW_SOURCE)).catch(() => null);
      } catch (_) {
        return Promise.resolve(null);
      }
    }
    if (isLocalhostHttp() && typeof window.fetch === "function") {
      return window.fetch("/api/v1/user-store/seed", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ seed: seedMap, source: WINDOW_SOURCE })
      }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    }
    return Promise.resolve(null);
  }

  function hydrateNow() {
    return fetchBackendStore().then((resp) => {
      if (!resp || !resp.ok || !resp.data || typeof resp.data !== "object") {
        hydrated = true;
        return { ok: false, hydrated: true };
      }
      const remoteData = resp.data;

      const seedMap = {};
      MANAGED_KEYS.forEach((k) => {
        if (!(k in remoteData)) {
          const lv = rawGet(k);
          if (lv !== null && lv !== "") {
            seedMap[k] = decodeValue(lv);
          }
        }
      });

      const changed = applyRemoteChanges(remoteData, [], "hydrate");
      hydrated = true;
      try {
        window.dispatchEvent(new CustomEvent("gsr-store-hydrated", { detail: { keys: changed, seeded: Object.keys(seedMap) } }));
      } catch (_) {}

      if (Object.keys(seedMap).length) {
        return sendSeedToBackend(seedMap).then(() => ({ ok: true, changed, seeded: Object.keys(seedMap) }));
      }
      return { ok: true, changed, seeded: [] };
    });
  }

  window.addEventListener("gsr-store-external-update", function (ev) {
    const d = (ev && ev.detail) || {};
    if (d.source && d.source === WINDOW_SOURCE) return;
    applyRemoteChanges(d.patch || {}, d.deleted || [], d.source || "external");
  });

  window.addEventListener("pywebviewready", function () {
    hydrateNow();
  }, { once: true });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      if (!hydrated) hydrateNow();
    }, { once: true });
  } else {
    setTimeout(function () { if (!hydrated) hydrateNow(); }, 0);
  }

  function get(key, fallback) {
    const raw = rawGet(key);
    if (raw === null) return fallback === undefined ? null : fallback;
    const dec = decodeValue(raw);
    return dec === null ? (fallback === undefined ? null : fallback) : dec;
  }

  function set(key, value) {
    const strVal = encodeValue(value);
    rawSet(key, strVal);
    queueManagedWrite(String(key), strVal);
    return value;
  }

  function patch(key, partial) {
    const cur = get(key, {});
    const base = (cur && typeof cur === "object" && !Array.isArray(cur)) ? cur : {};
    const next = Object.assign({}, base, partial || {});
    return set(key, next);
  }

  function remove(key) {
    rawRemove(String(key));
    queueManagedDelete(String(key));
  }

  function subscribe(keyOrWildcard, fn) {
    if (typeof fn !== "function") return function () {};
    const k = String(keyOrWildcard || "*");
    if (!listeners.has(k)) listeners.set(k, new Set());
    listeners.get(k).add(fn);
    return function () {
      if (listeners.has(k)) listeners.get(k).delete(fn);
    };
  }

  function exportBundle() {
    const data = {};
    MANAGED_KEYS.forEach((k) => {
      const r = rawGet(k);
      if (r !== null) data[k] = decodeValue(r);
    });
    return {
      schema_version: "1.0",
      exported_utc: new Date().toISOString(),
      source: WINDOW_SOURCE,
      data: data
    };
  }

  function importBundle(bundle) {
    const payload = (bundle && typeof bundle === "object" && bundle.data && typeof bundle.data === "object")
      ? bundle.data
      : bundle;
    if (!payload || typeof payload !== "object") return [];
    const imported = [];
    Object.keys(payload).forEach((k) => {
      if (!MANAGED_SET.has(k)) return;
      set(k, payload[k]);
      imported.push(k);
    });
    flushPendingToBackend();
    return imported;
  }

  window.GSRStore = {
    MANAGED_KEYS: MANAGED_KEYS.slice(),
    WINDOW_SOURCE: WINDOW_SOURCE,
    get: get,
    getRaw: rawGet,
    set: set,
    patch: patch,
    remove: remove,
    subscribe: subscribe,
    hydrateNow: hydrateNow,
    flushNow: flushPendingToBackend,
    exportBundle: exportBundle,
    importBundle: importBundle,
    isHydrated: function () { return hydrated; }
  };
})();
