// 앱 설치용 서비스 워커: 화면 파일만 보관하고, 대화·그림 요청은 항상 서버로 보낸다.
const CACHE = "tori-v1";
const SHELL = ["/", "/index.html", "/style.css", "/app.js", "/games.js", "/manifest.webmanifest", "/icons/icon-192.png"];
self.addEventListener("install", (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin || url.pathname.startsWith("/api/") || url.pathname.startsWith("/books/")) return;
  // 화면 파일: 최신 것을 먼저 받고, 서버가 꺼져 있으면 보관한 것을 쓴다
  e.respondWith(fetch(e.request).then((r) => { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); return r; }).catch(() => caches.match(e.request)));
});
