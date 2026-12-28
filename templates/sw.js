const CACHE_PREFIX = 'misra-cache-v5-';
const USER_ID = new URL(self.location.href).searchParams.get('user') || 'anonymous';
const CACHE_NAME = CACHE_PREFIX + encodeURIComponent(USER_ID);
const OFFLINE_URL = '/static/offline.html';
const MAX_PAGE_ENTRIES = 12;
const MAX_CACHE_BYTES = 16 * 1024 * 1024;
const STATIC_URLS = [
  '/static/manifest.json',
  '/static/icons/misra.svg',
  OFFLINE_URL,
  '/static/accounts/accounts.css',
  '/static/accounts/post-fonts.css',
  '/static/accounts/i18n.js',
  '/static/accounts/app.js',
  '/static/accounts/interface_text.json',
  '/static/accounts/transliteration.js',
  '/static/accounts/transliteration.css',
  '/static/js/offline-queue.js',
  '/static/posts/editor.js',
];
const PAGE_PATHS = new Set([
  '/posts/feed/',
  '/posts/search/',
  '/chats/',
  '/accounts/profile/',
]);

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(STATIC_URLS);
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const cacheNames = await caches.keys();
    await Promise.all(
      cacheNames
        .filter(name => name.startsWith('misra-cache-v') && name !== CACHE_NAME)
        .map(name => caches.delete(name)),
    );
    await self.clients.claim();
  })());
});

function isCacheablePage(response) {
  return response && response.ok && !response.redirected &&
    (response.headers.get('content-type') || '').includes('text/html');
}

function isAppPage(url) {
  return PAGE_PATHS.has(url.pathname) ||
    /^\/accounts\/u\/[^/]+\/$/.test(url.pathname);
}

async function pruneCache(cache) {
  const requests = await cache.keys();
  const pages = requests.filter(request =>
    !new URL(request.url).pathname.startsWith('/static/'),
  );
  for (const request of pages.slice(0, Math.max(0, pages.length - MAX_PAGE_ENTRIES))) {
    await cache.delete(request);
  }

  let totalBytes = 0;
  const entries = [];
  for (const request of await cache.keys()) {
    const response = await cache.match(request);
    if (!response) continue;
    const size = (await response.clone().blob()).size;
    totalBytes += size;
    entries.push({ request, size });
  }

  for (const entry of entries) {
    if (totalBytes <= MAX_CACHE_BYTES) break;
    if (new URL(entry.request.url).pathname.startsWith('/static/')) continue;
    await cache.delete(entry.request);
    totalBytes -= entry.size;
  }
}

async function cachePage(request, cache) {
  const response = await fetch(request);
  if (isCacheablePage(response)) {
    await cache.put(request, response.clone());
    await pruneCache(cache);
  }
  return response;
}

async function staleWhileRevalidate(request, isPage) {
  const cache = await caches.open(CACHE_NAME);
  const cached = await cache.match(request);
  const network = (isPage
    ? cachePage(request, cache)
    : fetch(request).then(async response => {
        if (response.ok) await cache.put(request, response.clone());
        return response;
      })
  ).catch(() => null);

  if (cached) return cached;

  const response = await network;
  if (response) return response;
  if (isPage) {
    return (await cache.match(OFFLINE_URL)) ||
      new Response('Оффлайн', {
        status: 503,
        headers: { 'Content-Type': 'text/plain; charset=utf-8' },
      });
  }
  return Response.error();
}

async function cacheFirst(request) {
  const cache = await caches.open(CACHE_NAME);
  const cached = await cache.match(request);
  if (cached) return cached;

  const response = await fetch(request);
  if (response.ok) await cache.put(request, response.clone());
  return response;
}

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (request.mode === 'navigate' && isAppPage(url)) {
    event.respondWith(staleWhileRevalidate(request, true));
    return;
  }

  if (url.pathname.startsWith('/static/')) {
    event.respondWith(cacheFirst(request));
  }
});
