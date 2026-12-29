(() => {
  let navigationSkeleton;

  const line = (width = 'w-100') => `<span class="skeleton skeleton-line ${width}"></span>`;
  const postCard = () => `
    <div class="skeleton-card" aria-hidden="true">
      <span class="skeleton skeleton-avatar"></span>
      <span class="skeleton-card__content">${line('w-75')}${line()}${line('w-50')}</span>
    </div>
  `;
  const dialogRow = () => `
    <div class="navigation-skeleton__row" aria-hidden="true">
      <span class="skeleton skeleton-avatar"></span>
      <span class="navigation-skeleton__row-copy">${line('w-50')}${line('w-75')}</span>
    </div>
  `;
  const layouts = {
    feed: () => `
      <div class="navigation-skeleton__mode-switch" aria-hidden="true">
        <span class="skeleton"></span><span class="skeleton"></span>
      </div>
      <div class="navigation-skeleton__tabs" aria-hidden="true">
        <span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span>
      </div>
      ${postCard()}${postCard()}${postCard()}
    `,
    search: () => `
      <div class="skeleton navigation-skeleton__search" aria-hidden="true"></div>
      <div class="navigation-skeleton__tabs" aria-hidden="true">
        <span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span>
      </div>
      <div class="navigation-skeleton__rows">${dialogRow()}${dialogRow()}${dialogRow()}</div>
      ${postCard()}${postCard()}
    `,
    chats: () => `
      <div class="skeleton skeleton-line navigation-skeleton__heading" aria-hidden="true"></div>
      <div class="skeleton navigation-skeleton__search" aria-hidden="true"></div>
      <div class="navigation-skeleton__notes" aria-hidden="true">
        <span class="skeleton navigation-skeleton__note"></span><span class="skeleton navigation-skeleton__note"></span><span class="skeleton navigation-skeleton__note"></span><span class="skeleton navigation-skeleton__note"></span>
      </div>
      <div class="navigation-skeleton__rows">${dialogRow()}${dialogRow()}${dialogRow()}${dialogRow()}</div>
    `,
    profile: () => `
      <div class="navigation-skeleton__profile-card" aria-hidden="true">
        <span class="skeleton navigation-skeleton__profile-avatar"></span>
        ${line('w-50')}${line('w-75')}${line()}
        <div class="navigation-skeleton__stats">
          <span class="navigation-skeleton__stat">${line('w-50')}${line('w-75')}</span>
          <span class="navigation-skeleton__stat">${line('w-50')}${line('w-75')}</span>
          <span class="navigation-skeleton__stat">${line('w-50')}${line('w-75')}</span>
        </div>
        <span class="skeleton navigation-skeleton__action"></span>
      </div>
      <div class="navigation-skeleton__tabs" aria-hidden="true">
        <span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span>
      </div>
      <div class="navigation-skeleton__post-grid" aria-hidden="true">
        <span class="skeleton navigation-skeleton__post-tile"></span><span class="skeleton navigation-skeleton__post-tile"></span>
      </div>
    `,
    create: () => `
      <div class="navigation-skeleton__editor-topbar" aria-hidden="true">
        <span class="skeleton" style="width:76px"></span><span class="skeleton" style="width:112px"></span><span class="skeleton" style="width:78px"></span>
      </div>
      <div class="navigation-skeleton__editor-card" aria-hidden="true">
        <span class="skeleton skeleton-line w-50"></span>${line('w-75')}${line()}${line()}${line('w-75')}${line('w-50')}
      </div>
      <div class="navigation-skeleton__editor-toolbar" aria-hidden="true">
        <span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span>
      </div>
    `,
    settings: () => `
      <div class="navigation-skeleton__heading skeleton skeleton-line" aria-hidden="true"></div>
      <div class="navigation-skeleton__field-card" aria-hidden="true">
        <span class="skeleton navigation-skeleton__settings-row"></span><span class="skeleton navigation-skeleton__settings-row"></span>
      </div>
      <div class="navigation-skeleton__field-card" aria-hidden="true">
        <span class="skeleton skeleton-line w-50"></span><span class="skeleton navigation-skeleton__settings-row"></span><span class="skeleton navigation-skeleton__settings-row"></span>
      </div>
    `,
    edit: () => `
      <div class="navigation-skeleton__heading skeleton skeleton-line" aria-hidden="true"></div>
      <div class="navigation-skeleton__field-card" aria-hidden="true">
        <div class="navigation-skeleton__row"><span class="skeleton skeleton-avatar"></span><span class="navigation-skeleton__row-copy">${line('w-50')}${line('w-75')}</span></div>
        ${line('w-50')}<span class="skeleton navigation-skeleton__settings-row"></span>
        ${line('w-50')}<span class="skeleton navigation-skeleton__settings-row" style="height:96px"></span>
        <span class="skeleton navigation-skeleton__action"></span>
      </div>
    `,
    detail: () => `
      <div class="navigation-skeleton__row" aria-hidden="true"><span class="skeleton" style="width:72px;height:40px;border-radius:999px"></span></div>
      ${postCard()}
      <div class="navigation-skeleton__field-card" aria-hidden="true">${line('w-50')}${line()}${line('w-75')}</div>
    `,
    auth: () => `
      <div class="navigation-skeleton__auth-card" aria-hidden="true">
        ${line('w-75')}${line()}<span class="skeleton navigation-skeleton__settings-row"></span>
        ${line('w-50')}<span class="skeleton navigation-skeleton__settings-row"></span>
        <span class="skeleton navigation-skeleton__action"></span>
      </div>
    `,
    account: () => `
      <div class="navigation-skeleton__heading skeleton skeleton-line" aria-hidden="true"></div>
      <div class="navigation-skeleton__field-card" aria-hidden="true">${dialogRow()}${dialogRow()}${dialogRow()}</div>
    `
  };

  function bindAvatarImages(root) {
    const images = [];
    if (root instanceof HTMLImageElement && (root.matches('.avatar') || root.matches('.avatar-image'))) {
      images.push(root);
    }
    if (root.querySelectorAll) {
      images.push(...root.querySelectorAll('img.avatar, img.avatar-image'));
    }

    images.forEach(image => {
      if (image.dataset.loadingBound) return;
      image.dataset.loadingBound = 'true';
      const wrapper = image.closest('.avatar-image-wrap');
      const placeholder = wrapper ? image.previousElementSibling : null;
      if (!wrapper) image.classList.add('skeleton');

      const finishLoading = () => {
        if (wrapper) {
          if (image.naturalWidth > 0) {
            image.classList.add('is-loaded');
          } else {
            image.remove();
          }
          placeholder?.remove();
        } else {
          image.classList.remove('skeleton');
        }
      };
      image.addEventListener('load', finishLoading, { once: true });
      image.addEventListener('error', finishLoading, { once: true });
      if (image.complete) finishLoading();
    });
  }

  bindAvatarImages(document);
  const avatarObserver = new MutationObserver(records => {
    records.forEach(record => {
      record.addedNodes.forEach(node => {
        if (node instanceof Element) bindAvatarImages(node);
      });
    });
  });
  avatarObserver.observe(document.body, { childList: true, subtree: true });

  function sectionFor(path) {
    if (/\/posts\/feed\/?$/.test(path)) return 'feed';
    if (/\/posts\/search\/?$/.test(path)) return 'search';
    if (/\/(?:chat\/chats|posts\/chats|chats)\/?$/.test(path)) return 'chats';
    if (/\/posts\/\d+\/edit\/?$/.test(path)) return 'create';
    if (/\/posts\/\d+\/?$/.test(path)) return 'detail';
    if (/\/accounts\/settings\/?$/.test(path)) return 'settings';
    if (/\/accounts\/profile\/edit\/?$/.test(path)) return 'edit';
    if (/\/accounts\/(?:profile\/?$|u\/[^/]+(?:\/(?:followers|following))?\/?$)/.test(path)) return 'profile';
    return null;
  }

  function showNavigationSkeleton(section) {
    if (!navigationSkeleton) {
      navigationSkeleton = document.createElement('div');
      navigationSkeleton.setAttribute('role', 'status');
      navigationSkeleton.setAttribute('aria-label', 'Загрузка раздела');
      document.body.appendChild(navigationSkeleton);
    }

    const layout = layouts[section] || layouts.feed;
    navigationSkeleton.className = `page-navigation-skeleton page-navigation-skeleton--${section} is-visible`;
    const header = document.querySelector('.app-shared-header:not(.hidden)');
    const nav = document.querySelector('.bottom-nav:not(.hidden):not([hidden]), .nav');
    const headerBottom = header ? header.getBoundingClientRect().bottom : 0;
    const navTop = nav ? nav.getBoundingClientRect().top : window.innerHeight;
    navigationSkeleton.style.setProperty('--navigation-skeleton-top', `${Math.max(0, headerBottom)}px`);
    navigationSkeleton.style.setProperty('--navigation-skeleton-bottom', `${Math.max(0, window.innerHeight - navTop)}px`);
    navigationSkeleton.innerHTML = `<div class="navigation-skeleton__screen navigation-skeleton__screen--${section}">${layout()}</div>`;
  }

  document.addEventListener('click', event => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if (!(event.target instanceof Element)) return;

    const messageAuthorButton = event.target.closest('button[data-message-author]');
    if (messageAuthorButton) {
      showNavigationSkeleton('chats');
      return;
    }

    const link = event.target.closest('a[href]');
    if (!link || (link.target && link.target !== '_self') || link.hasAttribute('download')) return;

    const destination = new URL(link.href, window.location.href);
    if (destination.origin !== window.location.origin) return;
    if (destination.pathname === window.location.pathname && destination.search === window.location.search) return;

    const section = sectionFor(destination.pathname);
    if (section) showNavigationSkeleton(section);
  }, true);
})();
