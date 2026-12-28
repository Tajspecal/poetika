(function () {
  'use strict';

  var STORAGE_KEY = 'misra-offline-actions-v1';
  var USER_KEY = 'misra-offline-user-v1';
  var actionPattern = /^\/(?:posts\/\d+\/api\/(?:like|bookmark)\/|accounts\/u\/[^/]+\/api\/follow\/)$/;
  var draining = false;
  var currentUser = document.currentScript ? document.currentScript.dataset.userId || '' : '';

  try {
    if (localStorage.getItem(USER_KEY) !== currentUser) {
      localStorage.removeItem(STORAGE_KEY);
      localStorage.setItem(USER_KEY, currentUser);
    }
  } catch (error) {
    console.error('Не удалось привязать оффлайн-очередь к аккаунту:', error);
  }

  function readQueue() {
    var saved = localStorage.getItem(STORAGE_KEY);
    if (!saved) return [];
    try {
      var queue = JSON.parse(saved);
      if (Array.isArray(queue)) return queue;
    } catch (error) {
      console.error('Не удалось прочитать очередь оффлайн-действий:', error);
    }
    localStorage.removeItem(STORAGE_KEY);
    return [];
  }

  function saveQueue(queue) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(queue));
  }

  function requestDetails(input, options) {
    var url = typeof input === 'string' ? input : input.url;
    var parsed = new URL(url, window.location.href);
    var headers = new Headers(typeof input === 'string' ? undefined : input.headers);
    new Headers(options.headers || {}).forEach(function (value, key) {
      headers.set(key, value);
    });
    var body = options.body;
    if (body === undefined && typeof input !== 'string') body = input.body;
    return {
      url: parsed.pathname + parsed.search,
      method: (options.method || (typeof input === 'string' ? 'GET' : input.method)).toUpperCase(),
      headers: Array.from(headers.entries()),
      body: typeof body === 'string' ? body : (body instanceof URLSearchParams ? body.toString() : null)
    };
  }

  function offlineResponse(headers) {
    var result = {};
    try {
      result = JSON.parse(decodeURIComponent(headers.get('X-Misra-Offline-Result') || '{}'));
    } catch (error) {
      console.error('Не удалось сформировать ответ для оффлайн-действия:', error);
    }
    return new Response(JSON.stringify(result), {
      status: 202,
      headers: { 'Content-Type': 'application/json' }
    });
  }

  async function queueRequest(details, headers) {
    var queue = readQueue();
    queue.push(details);
    saveQueue(queue);
    return offlineResponse(headers);
  }

  var originalFetch = window.fetch.bind(window);
  window.fetch = async function (input, options) {
    options = options || {};
    var details;
    try {
      details = requestDetails(input, options);
    } catch (error) {
      return originalFetch(input, options);
    }
    if (details.method !== 'POST' || !actionPattern.test(new URL(details.url, window.location.origin).pathname)) {
      return originalFetch(input, options);
    }
    var headers = new Headers(details.headers);
    if (!navigator.onLine) return queueRequest(details, headers);
    try {
      return await originalFetch(input, options);
    } catch (error) {
      await queueRequest(details, headers);
      return offlineResponse(headers);
    }
  };

  async function drainQueue() {
    if (draining || !navigator.onLine) return;
    draining = true;
    try {
      var queue = readQueue();
      while (queue.length && navigator.onLine) {
        var item = queue[0];
        var response;
        try {
          response = await originalFetch(item.url, {
            method: item.method,
            headers: item.headers,
            body: item.body,
            credentials: 'same-origin'
          });
        } catch (error) {
          break;
        }
        if (!response.ok) break;
        queue = readQueue();
        queue.shift();
        saveQueue(queue);
      }
    } finally {
      draining = false;
    }
  }

  window.addEventListener('online', drainQueue);
  drainQueue();
})();
