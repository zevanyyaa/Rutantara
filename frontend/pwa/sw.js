// Service worker Rutantara: offline cache + push.
const CACHE = "rutantara-v4.1-pvmbg-archive";
const PRECACHE = [
  "/app/public/index.html",
  "/app/public/css/geohazard.css?v=4.1",
  "/app/public/js/index.js?v=4.1",
  "/app/shared/css/app.build.css",
  "/app/shared/js/ui/icons.js",
  "/app/public/login.html",
  "/app/public/register.html",
  "/app/shared/css/app.css",
  "/app/shared/css/tokens.css",
  "/app/shared/js/core/api.js",
  "/app/shared/js/utils/format.js",
  "/app/shared/js/map/map.js",
  "/app/shared/js/ui/layout.js",
  "/app/shared/vendor/leaflet/leaflet.js",
  "/app/shared/vendor/leaflet/leaflet.css",
  "/app/shared/vendor/chart.umd.min.js",
  "/app/pwa/offline.html",
  "/app/pwa/manifest.json",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  // Jaringan dulu untuk API, cache cadangan untuk aset
  if (req.url.includes("/api/v1/")) {
    event.respondWith(
      fetch(req).catch(() => new Response(JSON.stringify({ error: "offline", detail: "Jaringan tidak tersedia" }), { status: 503, headers: { "Content-Type": "application/json" } }))
    );
    return;
  }
  event.respondWith(
    caches.match(req).then((cached) => cached || fetch(req).then((res) => {
      if (res.ok) { const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {}); }
      return res;
    }).catch(() => caches.match("/app/pwa/offline.html")))
  );
});

// Push notification
self.addEventListener("push", (event) => {
  let data = { title: "Rutantara", body: "Peringatan gempa", level: "waspada" };
  try { data = event.data.json(); } catch (e) {}
  event.waitUntil(
    self.registration.showNotification(data.title || "Rutantara", {
      body: data.body || "",
      icon: "/app/pwa/assets/icon-192.png",
      badge: "/app/pwa/assets/icon-192.png",
      data: data.data || {},
      tag: "rutantara-" + (data.level || "info"),
      requireInteraction: data.level === "darurat",
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(clients.openWindow("/app/user/index.html"));
});
