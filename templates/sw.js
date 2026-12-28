const CACHE_NAME = 'misra-cache-v3';
const AVATAR_CACHE_NAME = 'misra-avatar-cache-v2';
const MAX_PAGE_ENTRIES = 4;
const MAX_AVATAR_ENTRIES = 10;
const MAX_PAGE_CACHE_BYTES = 16 * 1024 * 1024;
const MAX_AVATAR_CACHE_BYTES = 4 * 1024 * 1024;
const OFFLINE_URL = '/static/offline.html';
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
  '/static/posts/editor.js'
];
const PAGE_PATHS = new Set([
  '/posts/feed/',
  '/posts/search/',
  '/chats/',
  '/accounts/profile/'
]);

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(STATIC_URLS);
    try {
      const feed = await fetch('/posts/feed/', { credentials: 'same-origin' });
      if (isCacheablePage(feed)) await cache.put('/posts/feed/', feed.clone());
    } catch (error) {
      console.info('Feed will be cached when it is first opened online.', error);
    }
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const cacheNames = await caches.keys();
    await Promise.all(cacheNames
      .filter(name =>
        (name.startsWith('misra-cache-') && name !== CACHE_NAME) ||
        (name.startsWith('misra-avatar-cache-') && name !== AVATAR_CACHE_NAME)
      )
      .map(name => caches.delete(name)));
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

async function updateCache(request, cache, isPage) {
  const response = await fetch(request);
  if (isPage ? isCacheablePage(response) : (response.ok || response.type === 'opaque')) {
    await cache.put(request, response.clone());
  }
  return response;
}

async function pruneCache(cacheName, maxEntries, isStaticCache) {
  const cache = await caches.open(cacheName);
  const requests = await cache.keys();
  const removable = isStaticCache
    ? requests.filter(request =>
        !request.url.endsWith('/static/manifest.json') &&
        !request.url.endsWith('/static/icons/misra.svg') &&
        !new URL(request.url).pathname.startsWith('/static/')
      )
    : requests;
  if (removable.length <= maxEntries) return;

  await Promise.all(
    removable
      .slice(0, removable.length - maxEntries)
      .map(request => cache.delete(request))
  );

  const remaining = await cache.keys();
  let totalBytes = 0;
  const entriesWithSize = [];
  for (const request of remaining) {
    const response = await cache.match(request);
    if (!response) continue;
    const blob = await response.clone().blob();
    totalBytes += blob.size;
    entriesWithSize.push({ request, size: blob.size });
  }

  const byteLimit = isStaticCache
    ? MAX_PAGE_CACHE_BYTES
    : MAX_AVATAR_CACHE_BYTES;
  if (totalBytes <= byteLimit) return;

  const protected = new Set([
    `${self.location.origin}/static/manifest.json`,
    `${self.location.origin}/static/icons/misra.svg`,
  ]);
  const removableBySize = entriesWithSize
    .filter(entry =>
      !protected.has(entry.request.url) &&
      !new URL(entry.request.url).pathname.startsWith('/static/')
    )
    .sort((a, b) => a.request.url.localeCompare(b.request.url));

  for (const entry of removableBySize) {
    if (totalBytes <= byteLimit) break;
    await cache.delete(entry.request);
    totalBytes -= entry.size;
  }
}

async function clearCachedPages() {
  const cache = await caches.open(CACHE_NAME);
  const requests = await cache.keys();
  await Promise.all(requests
    .filter(request => new URL(request.url).pathname.startsWith('/static/') === false)
    .map(request => cache.delete(request)));
}

async function staleWhileRevalidate(request, fallbackToOffline) {
  const cache = await caches.open(CACHE_NAME);
  const cached = await cache.match(request, { ignoreSearch: true });
  const isPage = fallbackToOffline;
  const network = updateCache(request, cache, isPage).catch(() => null);

  if (cached) {
    if (isPage) await pruneCache(CACHE_NAME, MAX_PAGE_ENTRIES, true);
    return cached;
  }
  const response = await network;
  if (response) return response;
  if (fallbackToOffline) {
    return (await cache.match(OFFLINE_URL)) ||
      new Response('Оффлайн', { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
  }
  return Response.error();
}

function isProfileAvatarRequest(request, url) {
  if (request.destination !== 'image') return false;

  return url.pathname.startsWith('/media/') ||
    url.pathname.includes('/avatars/');
}

async function cacheFirstAvatar(request) {
  const cache = await caches.open(AVATAR_CACHE_NAME);
  const cached = await cache.match(request, { ignoreSearch: true });
  if (cached) return cached;

  const response = await fetch(request);
  if (response.ok || response.type === 'opaque') {
    await cache.put(request, response.clone());
    await pruneCache(AVATAR_CACHE_NAME, MAX_AVATAR_ENTRIES, false);
  }
  return response;
}

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (isProfileAvatarRequest(request, url)) {
    event.respondWith(cacheFirstAvatar(request));
    return;
  }

  if (url.origin !== self.location.origin) {
    return;
  }

  if (request.mode === 'navigate' && url.pathname === '/accounts/login/') {
    event.waitUntil(clearCachedPages());
    return;
  }

  if (request.mode === 'navigate' && isAppPage(url)) {
    event.respondWith(staleWhileRevalidate(request, true));
    return;
  }

  if (url.pathname.startsWith('/static/')) {
    event.respondWith(staleWhileRevalidate(request, false));
  }
});
