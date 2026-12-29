/*
 * 스타 승률표 · 승부의 신 — Service Worker
 * · 같은 출처(앱 셸: html/css/js/manifest/icon)만 캐시합니다.
 * · Firestore(firestore.googleapis.com), Firebase SDK(gstatic.com) 등
 *   외부 요청은 fetch 핸들러를 거치지 않고 그대로 네트워크로 보냅니다.
 * · 앱 파일을 고쳐서 다시 배포할 때는 아래 CACHE_NAME 버전을 올려 주세요.
 */
const CACHE_NAME = 'star-league-shell-v3';

const APP_SHELL = [
  './',
  './index.html',
  './style.css',
  './logic.js',
  './app.js',
  './manifest.json',
  './icon-192.png',
  './icon-512.png',
  './icon-maskable-512.png',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) =>
        Promise.all(
          APP_SHELL.map((path) =>
            cache.add(new Request(path, { cache: 'reload' })).catch(() => {
              /* 개별 파일 캐시 실패는 설치를 막지 않음 */
            })
          )
        )
      )
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  let url;
  try {
    url = new URL(req.url);
  } catch (_) {
    return;
  }

  // 외부 출처(Firestore, Firebase SDK CDN 등)는 절대 건드리지 않음
  if (url.origin !== self.location.origin) return;

  // 페이지 이동(navigation): 네트워크 우선 → 실패 시 캐시된 index.html
  if (req.mode === 'navigate') {
    event.respondWith(
      (async () => {
        try {
          const fresh = await fetch(req);
          if (fresh && fresh.ok) {
            const cache = await caches.open(CACHE_NAME);
            cache.put('./index.html', fresh.clone()).catch(() => {});
          }
          return fresh;
        } catch (_) {
          const cache = await caches.open(CACHE_NAME);
          return (
            (await cache.match('./index.html')) ||
            (await cache.match('./')) ||
            new Response('오프라인 상태예요. 인터넷에 연결한 뒤 다시 열어 주세요.', {
              status: 503,
              headers: { 'Content-Type': 'text/plain; charset=utf-8' },
            })
          );
        }
      })()
    );
    return;
  }

  // 같은 출처 정적 파일: 네트워크 우선(캐시 갱신) → 실패 시 캐시
  event.respondWith(
    (async () => {
      try {
        const fresh = await fetch(req);
        if (fresh && fresh.ok) {
          const cache = await caches.open(CACHE_NAME);
          cache.put(req, fresh.clone()).catch(() => {});
        }
        return fresh;
      } catch (_) {
        const cache = await caches.open(CACHE_NAME);
        const cached = (await cache.match(req, { ignoreSearch: true })) || (await cache.match('./index.html'));
        if (cached) return cached;
        return new Response('', { status: 504, statusText: 'Offline' });
      }
    })()
  );
});
