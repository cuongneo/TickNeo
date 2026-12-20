const CACHE_NAME = "tickneo-pwa-v2.0.7";
const ASSETS = ["./", "./index.html", "./app.html", "./manifest.json", "./icon-192.png", "./icon-512.png", "./apple-touch-icon.png", "./og-banner.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(
    caches.open(CACHE_NAME)
      .then((c) => c.addAll(ASSETS.map((u) => new Request(u, { cache: "reload" }))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const url = e.request.url;
  if (url.includes("api.github.com") || url.includes("workers.dev")) return;
  const isHtml = e.request.mode === "navigate" || url.endsWith(".html") || url.endsWith("/");
  e.respondWith(
    fetch(isHtml ? new Request(e.request, { cache: "no-store" }) : e.request)
      .catch(() => caches.match(e.request))
  );
});
