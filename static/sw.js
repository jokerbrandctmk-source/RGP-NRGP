const CACHE_NAME = "gateflow-erp-offline-v17";
const API_CACHE = "gateflow-erp-api-v2";
const APP_SHELL = [
  "/",
  "/index.html",
  "/styles.css",
  "/app.js",
  "/manifest.json",
  "/gateflow-erp-logo.png",
  "/gateflow-e-logo.png",
  "/imet-logo.png",
  "/gateflow-logo-192.png",
  "/gateflow-logo-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME && k !== API_CACHE).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);

  // API requests: Network-first, save snapshot to API_CACHE so data still loads when offline
  if (url.pathname.startsWith("/api/")) {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res && res.status === 200) {
            const copy = res.clone();
            caches.open(API_CACHE).then((cache) => cache.put(req, copy));
          }
          return res;
        })
        .catch(() =>
          caches.match(req).then((cached) => {
            if (cached) return cached;
            // Fallback to cached response for same endpoint path (ignoring query filters)
            return caches.match(url.pathname, { ignoreSearch: true }).then((baseCached) => {
              if (baseCached) return baseCached;
              // Return clean offline-safe JSON so the UI doesn't crash with a 503 error toast
              let emptyBody = {};
              if (url.pathname.includes("/passes")) emptyBody = { passes: [] };
              else if (url.pathname.includes("/parties")) emptyBody = { parties: [] };
              else if (url.pathname.includes("/inventory/items")) emptyBody = { items: [] };
              else if (url.pathname.includes("/inventory/txns")) emptyBody = { txns: [] };
              else if (url.pathname.includes("/inventory/dashboard")) emptyBody = { kpis: {}, categories: [], recent_txns: [] };
              return new Response(JSON.stringify(emptyBody), {
                status: 200,
                headers: { "Content-Type": "application/json", "X-GateFlow-Offline": "1" },
              });
            });
          })
        )
    );
    return;
  }

  // Same-origin static assets: network-first with offline cache fallback
  if (url.origin === self.location.origin) {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res && res.status === 200) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
          }
          return res;
        })
        .catch(() => caches.match(req).then((hit) => hit || caches.match("/index.html")))
    );
  }
});
