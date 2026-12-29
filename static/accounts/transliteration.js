(() => {
  const dataByUrl = new Map();

  function csrfToken() {
    const match = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : '';
  }

  function render(panel, original, data, tab) {
    const output = panel.querySelector('[data-transliteration-output]');
    const source = original;
    output.className = `${source.className} transliteration-inline__text`;
    output.style.cssText = source.style.cssText;
    output.dir = tab === 'fa' ? 'rtl' : 'ltr';
    if (tab === 'fa') output.style.textAlign = 'right';
    output.textContent = data[tab] || '';
    panel.querySelectorAll('[data-transliteration-tab]').forEach((button) => {
      const active = button.dataset.transliterationTab === tab;
      button.classList.toggle('active', active);
      button.setAttribute('aria-selected', String(active));
    });
    panel.dataset.activeTab = tab;
  }

  async function toggle(button) {
    const card = button.closest('.post-card, .detail-post-card');
    const original = card?.querySelector('[data-transliteration-original]');
    const panel = card?.querySelector('[data-transliteration-panel]');
    const label = button.querySelector('[data-transliteration-label]');
    if (!original || !panel || !label) return;

    if (!panel.hidden) {
      panel.hidden = true;
      original.hidden = false;
      label.textContent = 'Транслитерация';
      button.setAttribute('aria-label', 'Транслитерация');
      button.title = 'Транслитерация';
      button.setAttribute('aria-expanded', 'false');
      return;
    }

    let url = button.dataset.transliterationUrl;
    if (!url) return;
    if (url.includes('/0/api/transliterate/')) {
      const postId = button.dataset.transliterate;
      if (!postId?.startsWith('db-')) return;
      url = url.replace('/0/api/transliterate/', `/${encodeURIComponent(postId.slice(3))}/api/transliterate/`);
    }
    button.disabled = true;

    try {
      let data = dataByUrl.get(url);
      if (!data) {
        const response = await fetch(url, {
          method: 'POST',
          headers: { 'X-CSRFToken': csrfToken() },
        });
        const body = await response.text();
        let result;
        try {
          result = JSON.parse(body);
        } catch {
          const loginRedirect = response.redirected &&
            /\/accounts\/login\/?$/.test(new URL(response.url).pathname);
          throw new Error(loginRedirect
            ? 'Сеанс завершился. Войдите заново и повторите попытку.'
            : `Сервер вернул не JSON (HTTP ${response.status}). Проверьте маршрут и логи деплоя.`);
        }
        if (!response.ok) throw new Error(result.error || 'Не удалось выполнить транслитерацию.');
        data = result.data;
        dataByUrl.set(url, data);
      }

      panel.querySelector('.transliteration-inline__tabs').hidden = false;
      panel.__transliterationData = data;
      const tab = panel.dataset.activeTab || (data.source === 'lat' ? 'lat' : 'tg');
      render(panel, original, data, tab);
      panel.hidden = false;
      original.hidden = true;
      label.textContent = 'Показать оригинал';
      button.setAttribute('aria-label', 'Показать оригинал');
      button.title = 'Показать оригинал';
      button.setAttribute('aria-expanded', 'true');
    } catch (error) {
      const output = panel.querySelector('[data-transliteration-output]');
      panel.querySelector('.transliteration-inline__tabs').hidden = true;
      output.textContent = error.message;
      panel.hidden = false;
      original.hidden = true;
      label.textContent = 'Показать оригинал';
      button.setAttribute('aria-label', 'Показать оригинал');
      button.title = 'Показать оригинал';
      button.setAttribute('aria-expanded', 'true');
    } finally {
      button.disabled = false;
    }
  }

  document.addEventListener('click', (event) => {
    const tabButton = event.target.closest('[data-transliteration-tab]');
    if (tabButton) {
      const panel = tabButton.closest('[data-transliteration-panel]');
      const original = panel?.previousElementSibling;
      if (panel?.__transliterationData && original) {
        render(panel, original, panel.__transliterationData, tabButton.dataset.transliterationTab);
      }
      return;
    }

    const toggleButton = event.target.closest('[data-transliterate]');
    if (toggleButton) {
      event.preventDefault();
      event.stopPropagation();
      toggle(toggleButton);
    }
  });
})();
