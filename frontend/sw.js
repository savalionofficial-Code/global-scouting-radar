/* ============================================================================
 * Global Scouting Radar -- Offline-Capable Service Worker (PWA v1)
 * ============================================================================ */
"use strict";

const SHELL_CACHE = "gsr-shell-v46";
const DATA_CACHE = "gsr-data-v1";
const TILE_CACHE = "gsr-tiles-v1";
const MAX_TILES = 180;

const APP_SHELL_URLS = [
  "./global-scouting-map.html",
  "./manifest.json",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./splash.html",
  "./icons/brand-emblem.svg",
  "./coverage-health.js",
  "./purchasing-power-overlay.js",
  "./decision-suite.js",
  "./application-crm.js",
  "./urgency-signals.js",
  "./commute-radius.js",
  "./priority-ranker.js",
  "./stack-lang-filter.js",
  "./suitability-gates.js",
  "./prep-dossier.js",
  "./seasonal-calendar.js",
  "./desktop-stability.js",
  "./region-explorer.js",
  "./role-inspector.js",
  "./cv-vault.js",
  "./theme-tokens.css",
  "./state-store.js",
  "./theme-engine.js",
  "./motion-engine.js",
  "./display-settings.js",
  "./workspace-chrome.js",
  "./toolbar-studio.js",
  "./skill-pathways.js",
  "./vendor/maplibre-gl.css",
  "./vendor/maplibre-gl.js",
  "./globe-view.js",
  "./mobile-pwa.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(SHELL_CACHE).then((cache) =>
      Promise.allSettled(
        APP_SHELL_URLS.map((u) => cache.add(new Request(u, { cache: "reload" })))
      )
    ).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  const keep = new Set([SHELL_CACHE, DATA_CACHE, TILE_CACHE]);
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => !keep.has(k)).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") self.skipWaiting();
});

async function trimTileCache() {
  const cache = await caches.open(TILE_CACHE);
  const keys = await cache.keys();
  if (keys.length > MAX_TILES) {
    for (let i = 0; i < keys.length - MAX_TILES; i++) {
      await cache.delete(keys[i]);
    }
  }
}

async function networkFirst(request, cacheName, fallbackUrl) {
  const cache = await caches.open(cacheName);
  try {
    const resp = await fetch(request);
    if (resp && (resp.ok || resp.type === "opaque")) {
      cache.put(request, resp.clone()).catch(() => {});
    }
    return resp;
  } catch (_) {
    const cached = await cache.match(request, { ignoreSearch: true });
    if (cached) return cached;
    if (fallbackUrl) {
      const fb = await cache.match(fallbackUrl);
      if (fb) return fb;
    }
    return new Response("Offline -- cached resource unavailable.", {
      status: 503,
      headers: { "Content-Type": "text/plain; charset=utf-8" }
    });
  }
}

async function cacheFirst(request, cacheName, isTile) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request);
  if (cached) return cached;
  try {
    const resp = await fetch(request);
    if (resp && (resp.ok || resp.type === "opaque")) {
      cache.put(request, resp.clone()).catch(() => {});
      if (isTile) trimTileCache().catch(() => {});
    }
    return resp;
  } catch (_) {
    return new Response("", { status: 504 });
  }
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.protocol !== "http:" && url.protocol !== "https:") return;

  const p = url.pathname.toLowerCase();
  if (
    p.includes("/data/") ||
    p.endsWith(".geojson") ||
    p.endsWith("opportunities.json") ||
    p.endsWith("coverage_health.json") ||
    p.endsWith("market_telemetry.json") ||
    p.endsWith("seasonal_hiring.json") ||
    p.endsWith("region_profiles.json") ||
    p.endsWith("regional_purchasing_power.js")
  ) {
    event.respondWith(networkFirst(req, DATA_CACHE, null));
    return;
  }

  if (
    url.hostname.includes("arcgisonline.com") ||
    url.hostname.includes("openstreetmap.org") ||
    url.hostname.includes("cartocdn.com")
  ) {
    event.respondWith(cacheFirst(req, TILE_CACHE, true));
    return;
  }

  if (
    url.hostname.includes("unpkg.com") ||
    url.hostname.includes("cdnjs.cloudflare.com") ||
    url.hostname.includes("cdn.jsdelivr.net")
  ) {
    event.respondWith(cacheFirst(req, SHELL_CACHE, false));
    return;
  }

  if (req.mode === "navigate") {
    event.respondWith(networkFirst(req, SHELL_CACHE, "./global-scouting-map.html"));
    return;
  }

  if (url.origin === self.location.origin) {
    event.respondWith(networkFirst(req, SHELL_CACHE, null));
  }
});
