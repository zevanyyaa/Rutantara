// Service worker Rutantara: offline cache + push.
const CACHE = "rutantara-v4.3.18";
const PRECACHE = [
  "/",
  "/app/public/index.html",
  "/app/pwa/register.js?v=4.3.0",
  "/app/public/css/geohazard.css?v=4.3.11",
  "/app/public/js/index.js?v=4.3.15",
  "/app/shared/css/app.build.css?v=4.4.0",
  "/app/shared/css/print.css",
  "/app/shared/js/ui/icons.js",
  "/app/public/login.html",
  "/app/public/register.html",
  "/app/public/lupa-password.html",
  "/app/public/verifikasi.html",
  "/app/public/js/verifikasi.js?v=4.3.0",
  "/app/shared/js/ui/theme.js?v=4.3.0",
  "/app/shared/js/core/api.js",
  "/app/shared/js/utils/format.js?v=4.3.0",
  "/app/shared/js/map/map.js",
  "/app/shared/js/ui/layout.js?v=4.4.1",
  "/app/shared/vendor/leaflet/leaflet.js",
  "/app/shared/vendor/leaflet/leaflet.css",
  "/app/shared/vendor/leaflet/images/marker-icon.png",
  "/app/shared/vendor/leaflet/images/marker-icon-2x.png",
  "/app/shared/vendor/leaflet/images/marker-shadow.png",
  "/app/shared/vendor/chart.umd.min.js",
  "/app/pwa/offline.html",
  "/app/pwa/manifest.json",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k.startsWith("rutantara-") && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/v1/")) {
    event.respondWith(
      fetch(req).catch(() => new Response(JSON.stringify({ error: "offline", detail: "Jaringan tidak tersedia" }), { status: 503, headers: { "Content-Type": "application/json" } }))
    );
    return;
  }
  if (url.pathname !== "/" && !url.pathname.startsWith("/app/")) return;
  if (req.mode === "navigate") {
    event.respondWith(fetch(req).catch(async () =>
      (await caches.match(url.pathname)) || caches.match("/app/pwa/offline.html")
    ));
    return;
  }
  event.respondWith(caches.match(req).then((cached) => cached || fetch(req)));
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
