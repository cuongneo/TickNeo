const CACHE_NAME = "tickneo-pwa-v2.3.0";
const ASSETS = ["./", "./index.html", "./app.html", "./manifest.json", "./icon-192.png", "./icon-512.png", "./apple-touch-icon.png", "./og-banner.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(
    caches.open(CACHE_NAME)
      .then((c) => c.addAll(ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  const url = e.request.url;
  if (url.includes("api.github.com") || url.includes("workers.dev") || url.includes("tickneo-auth.cuongthethoi.com")) return;
  const isHtml = e.request.mode === "navigate" || url.endsWith(".html") || url.endsWith("/");
  e.respondWith(
    (isHtml ? fetch(url, { cache: "no-store", credentials: "same-origin" }) : fetch(e.request))
      .catch(() => caches.match(e.request))
  );
});
