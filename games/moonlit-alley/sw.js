/* 호롱이 수학 모험 오프라인 캐시 (앱·홈 화면 설치용)
   - 페이지(HTML)와 json: 인터넷 먼저 → 안 되면 저장본 (업데이트가 바로 보이게)
   - 그림·소리·글꼴: 저장본 먼저 보여 주고 뒤에서 새로 받아 둠
   - 로그인·랭킹 같은 다른 서버 요청은 건드리지 않음 */
const V = 'horongi-v1';
const PRE = ['./', 'en/', 'manifest.webmanifest', 'icons/icon-192.png', 'app-icon.png'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(V).then(c => c.addAll(PRE)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
const FONT = /^https:\/\/fonts\.(googleapis|gstatic)\.com\//;
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET' || r.headers.has('range')) return;
  const u = new URL(r.url), same = u.origin === location.origin;
  if (!same && !FONT.test(r.url)) return;
  if (same && !u.pathname.startsWith(new URL('./', location).pathname)) return;
  const fresh = r.mode === 'navigate' || /\.(html|json|webmanifest)$/.test(u.pathname) || u.pathname.endsWith('/');
  if (fresh) {
    e.respondWith(fetch(r).then(res => {
      if (res.ok) { const cp = res.clone(); caches.open(V).then(c => c.put(r, cp)); }
      return res;
    }).catch(() => caches.match(r, { ignoreSearch: true }).then(m => m || caches.match('./'))));
    return;
  }
  e.respondWith(caches.open(V).then(c => c.match(r).then(m => {
    const net = fetch(r).then(res => { if (res.ok || res.type === 'opaque') c.put(r, res.clone()); return res; }).catch(() => m);
    return m || net;
  })));
});
