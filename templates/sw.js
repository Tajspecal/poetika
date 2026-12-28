const CACHE_NAME = 'misra-pwa-test-v1';
const OFFLINE_URL = '/static/offline.html';

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.put(
      '/static/manifest.json',
      await fetch('/static/manifest.json'),
    );
    await cache.put(
      '/static/icons/misra.svg',
      await fetch('/static/icons/misra.svg'),
    );
    await cache.put(
      OFFLINE_URL,
      await fetch(OFFLINE_URL),
    );
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const cacheNames = await caches.keys();
    await Promise.all(
      cacheNames
        .filter(name => name !== CACHE_NAME)
        .map(name => caches.delete(name)),
    );
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', event => {
  if (event.request.method !== 'GET') return;

  const url = new URL(event.request.url);
  if (url.origin === self.location.origin &&
      (url.pathname === '/static/manifest.json' ||
       url.pathname === '/static/icons/misra.svg' ||
       url.pathname === OFFLINE_URL)) {
    event.respondWith(caches.match(event.request));
  }
});
