/* DiabCare 221 — Service Worker (ACC-01 / ACC-04)
 * - Interface (HTML/JS/CSS/polices) : stale-while-revalidate → l'application s'ouvre sans réseau.
 * - API : jamais mise en cache (données de santé, en-tête no-store) ; les saisies hors-ligne passent
 *   par la file IndexedDB de l'application, synchronisée au retour du réseau.
 */
const VERSION = "dc-v1";
const SHELL = ["/", "/connexion", "/patient", "/patient/mesures", "/patient/traitements", "/manifest.webmanifest", "/icon.svg", "/icon-192.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL).catch(() => {})).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== location.origin || url.pathname.startsWith("/api/")) return;
  if (req.mode === "navigate") {
    e.respondWith(
      fetch(req).then((res) => { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req, copy)); return res; })
        .catch(() => caches.match(req).then((r) => r || caches.match("/patient") || caches.match("/")))
    );
    return;
  }
  e.respondWith(
    caches.match(req).then((cached) => {
      const net = fetch(req).then((res) => { if (res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req, copy)); } return res; }).catch(() => cached);
      return cached || net;
    })
  );
});

self.addEventListener("message", (e) => { if (e.data === "skip-waiting") self.skipWaiting(); });
