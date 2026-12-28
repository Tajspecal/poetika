(function () {
  'use strict';

  var STORAGE_KEY = 'misra-offline-actions-v1';
  var USER_KEY = 'misra-offline-user-v1';
  var actionPattern = /^\/(?:posts\/\d+\/api\/(?:like|bookmark)\/|accounts\/u\/[^/]+\/api\/follow\/)$/;
  var duplicateWindowMs = 1000;
  var draining = false;
  var recentRequests = Object.create(null);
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
    var bodyKey = '';
    var supportedBody = true;
    if (typeof body === 'string') {
      bodyKey = body;
    } else if (body instanceof URLSearchParams) {
      bodyKey = body.toString();
    } else if (typeof FormData !== 'undefined' && body instanceof FormData) {
      bodyKey = JSON.stringify(Array.from(body.entries()).map(function (entry) {
        var value = entry[1];
        return [
          entry[0],
          typeof value === 'string'
            ? value
            : [value.name, value.size, value.type, value.lastModified]
        ];
      }));
    } else if (body != null) {
      supportedBody = false;
    }
    return {
      origin: parsed.origin,
      url: parsed.pathname + parsed.search,
      method: (options.method || (typeof input === 'string' ? 'GET' : input.method)).toUpperCase(),
      headers: Array.from(headers.entries()),
      body: typeof body === 'string' ? body : (body instanceof URLSearchParams ? body.toString() : null),
      bodyKey: bodyKey,
      supportedBody: supportedBody
    };
  }

  function deduplicatedRequest(key, send) {
    var now = Date.now();
    var existing = recentRequests[key];
    if (existing && (!existing.settled || existing.expiresAt > now)) {
      return existing.promise.then(function (response) {
        return response.clone();
      });
    }

    var entry = { settled: false, expiresAt: 0, promise: null };
    entry.promise = Promise.resolve().then(send).then(function (response) {
      entry.settled = true;
      entry.expiresAt = Date.now() + duplicateWindowMs;
      window.setTimeout(function () {
        if (recentRequests[key] === entry) delete recentRequests[key];
      }, duplicateWindowMs);
      return response;
    }, function (error) {
      if (recentRequests[key] === entry) delete recentRequests[key];
      throw error;
    });
    recentRequests[key] = entry;
    return entry.promise.then(function (response) {
      return response.clone();
    });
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
  window.fetch = function (input, options) {
    options = options || {};
    var details;
    try {
      details = requestDetails(input, options);
    } catch (error) {
      return originalFetch(input, options);
    }
    var isQueuedAction = details.method === 'POST' &&
      actionPattern.test(new URL(details.url, window.location.origin).pathname);
    var shouldDeduplicate = details.method !== 'GET' && details.method !== 'HEAD' &&
      details.supportedBody;
    var key = details.method + ':' + details.origin + details.url + ':' + details.bodyKey;
    var send = function () {
      if (!isQueuedAction) return originalFetch(input, options);
      var headers = new Headers(details.headers);
      if (!navigator.onLine) return queueRequest(details, headers);
      return originalFetch(input, options).catch(function () {
        return queueRequest(details, headers).then(function () {
          return offlineResponse(headers);
        });
      });
    };
    if (shouldDeduplicate) {
      return deduplicatedRequest(key, send);
    }
    return send();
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
  document.addEventListener('submit', function (event) {
    var form = event.target;
    if (!(form instanceof HTMLFormElement)) return;
    if (form.dataset.misraSubmissionPending === 'true') {
      event.preventDefault();
      event.stopImmediatePropagation();
      return;
    }
    form.dataset.misraSubmissionPending = 'true';
    window.setTimeout(function () {
      if (event.defaultPrevented) delete form.dataset.misraSubmissionPending;
    }, 0);
  }, true);
  window.addEventListener('pageshow', function () {
    document.querySelectorAll('form[data-misra-submission-pending="true"]').forEach(function (form) {
      delete form.dataset.misraSubmissionPending;
    });
  });
  drainQueue();
})();
