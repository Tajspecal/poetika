(() => {
  const language = document.documentElement.lang || 'ru';
  const catalogUrl = document.documentElement.dataset.interfaceCatalog;

  if (language === 'ru' || !catalogUrl) return;

  fetch(catalogUrl)
    .then((response) => {
      if (!response.ok) throw new Error(`Failed to load translations: ${response.status}`);
      return response.json();
    })
    .then((catalog) => {
      const translations = new Map();
      catalog.entries.forEach((entry) => {
        const source = entry.translations?.ru;
        const translation = entry.translations?.[language];
        if (source && translation) translations.set(source, translation);
      });

      const translateValue = (value) => {
        const trimmed = value.trim();
        const translated = translations.get(trimmed);
        if (!translated) return value;
        const start = value.indexOf(trimmed);
        return `${value.slice(0, start)}${translated}${value.slice(start + trimmed.length)}`;
      };

      const translateNode = (node) => {
        const current = node.textContent;
        const translated = translateValue(current);
        if (translated !== current) node.textContent = translated;
      };

      const translateElement = (root) => {
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
          acceptNode(node) {
            if (!node.textContent.trim()) return NodeFilter.FILTER_REJECT;
            if (node.parentElement?.closest('script, style')) return NodeFilter.FILTER_REJECT;
            return NodeFilter.FILTER_ACCEPT;
          },
        });
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          translateNode(node);
        }

        const elements = root.querySelectorAll
          ? [root, ...root.querySelectorAll('[placeholder], [aria-label], [title], [alt]')]
          : [root];
        elements.forEach((element) => {
          ['placeholder', 'aria-label', 'title', 'alt'].forEach((attribute) => {
            if (element.hasAttribute?.(attribute)) {
              element.setAttribute(attribute, translateValue(element.getAttribute(attribute)));
            }
          });
        });
      };

      translateElement(document.body);
      document.title = translateValue(document.title);

      new MutationObserver((mutations) => {
        mutations.forEach((mutation) => {
          mutation.addedNodes.forEach((node) => {
            if (node.nodeType === Node.ELEMENT_NODE) translateElement(node);
            else if (node.nodeType === Node.TEXT_NODE) translateNode(node);
          });
          if (mutation.type === 'characterData') {
            translateNode(mutation.target);
          }
        });
      }).observe(document.body, { childList: true, characterData: true, subtree: true });
    })
    .catch((error) => {
      console.error(error);
    });
})();
