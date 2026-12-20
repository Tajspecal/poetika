(() => {
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const form = $('#post-create-form');
  if (!form) return;

  const step1 = $('#editor-step-1');
  const step2 = $('#editor-step-2');
  const card = $('#editor-card');
  const titleInput = $('#id_title');
  const authorInput = $('#id_author_display');
  const titleDetail = $('#id_title_detail');
  const textInput = $('#id_text');
  const postTypeInput = $('[name="post_type"]', form);
  const themeInput = $('#id_theme');
  const fontInput = $('#id_font');
  const alignInput = $('#id_align');
  const titleAlignInput = $('#id_title_align');
  const authorAlignInput = $('#id_author_align');
  const sizeInput = $('#id_font_size');
  const titleSizeInput = $('#id_title_font_size');
  const authorSizeInput = $('#id_author_font_size');
  const customBackgroundInput = $('#id_custom_background');
  const frameInput = $('#id_frame');
  const frameColorInput = $('#id_frame_color');

  const formats = [
    { id: 'poem', label: 'Стих', badge: 'badge-poem', icon: '' },
    { id: 'song', label: 'Песня', badge: 'badge-song', icon: '♪ ' },
    { id: 'quote', label: 'Цитата', badge: 'badge-quote', icon: '' },
    { id: 'prose', label: 'Проза', badge: 'badge-prose', icon: '' },
  ];
  const formatMap = Object.fromEntries(formats.map((item) => [item.id, item]));
  const backgroundCategories = ['Все', 'Светлые', 'Тёмные', 'Пастель', 'Градиенты'];
  const backgrounds = [
    { id: 'parchment', name: 'Пергамент', category: 'Светлые', bg: 'linear-gradient(145deg,#FDF9F1,#EFE2C9)', color: '#2C2219' },
    { id: 'minimal', name: 'Минимал', category: 'Светлые', bg: '#FFFFFF', color: '#1C1F24' },
    { id: 'ivory', name: 'Слоновая', category: 'Светлые', bg: '#FAF5EC', color: '#2B241D' },
    { id: 'linen', name: 'Лён', category: 'Светлые', bg: '#F2ECE1', color: '#2A2520' },
    { id: 'paper', name: 'Бумага', category: 'Светлые', bg: '#F5F2EB', color: '#22201E' },
    { id: 'sand', name: 'Песок', category: 'Светлые', bg: '#EFE3CE', color: '#382B1E' },
    { id: 'night', name: 'Ночь', category: 'Тёмные', bg: 'linear-gradient(145deg,#1D203C,#0F1124)', color: '#F4F1EA' },
    { id: 'emerald', name: 'Изумруд', category: 'Тёмные', bg: 'linear-gradient(145deg,#134037,#09211D)', color: '#EAF6F2' },
    { id: 'graphite', name: 'Графит', category: 'Тёмные', bg: 'linear-gradient(145deg,#2E323A,#1B1E23)', color: '#F3F4F6' },
    { id: 'bordeaux', name: 'Бордо', category: 'Тёмные', bg: 'linear-gradient(145deg,#4A1C28,#260E14)', color: '#FBEFF2' },
    { id: 'espresso', name: 'Эспрессо', category: 'Тёмные', bg: 'linear-gradient(145deg,#3A261E,#1F1410)', color: '#F6ECE4' },
    { id: 'abyss', name: 'Глубина', category: 'Тёмные', bg: 'linear-gradient(145deg,#12263A,#091420)', color: '#EBF4FA' },
    { id: 'sakura', name: 'Сакура', category: 'Пастель', bg: 'linear-gradient(135deg,#FFF1F5,#F4CBD9)', color: '#3F1E2C' },
    { id: 'mint', name: 'Мята', category: 'Пастель', bg: '#E6F4EE', color: '#1F3A30' },
    { id: 'lavender', name: 'Лаванда', category: 'Пастель', bg: '#EFEAF8', color: '#2F2544' },
    { id: 'sky', name: 'Небо', category: 'Пастель', bg: '#E8F2FA', color: '#1B3144' },
    { id: 'peach', name: 'Персик', category: 'Пастель', bg: '#FCEEE6', color: '#42281D' },
    { id: 'sage', name: 'Шалфей', category: 'Пастель', bg: '#E9EFE8', color: '#253324' },
    { id: 'sunset', name: 'Закат', category: 'Градиенты', bg: 'linear-gradient(145deg,#FFEEE2,#F7CBBF 55%,#E6B0BC)', color: '#3D2021' },
    { id: 'dawn', name: 'Рассвет', category: 'Градиенты', bg: 'linear-gradient(145deg,#FFF3E0,#F8D0C8 50%,#C9D6F0)', color: '#2C2430' },
    { id: 'twilight', name: 'Сумерки', category: 'Градиенты', bg: 'linear-gradient(145deg,#2C3E50,#4CA1AF)', color: '#F4FAFA' },
    { id: 'amber', name: 'Янтарь', category: 'Градиенты', bg: 'linear-gradient(145deg,#F6D365,#FDA085)', color: '#3A2312' },
    { id: 'aurora', name: 'Аврора', category: 'Градиенты', bg: 'linear-gradient(145deg,#134E5E,#71B280)', color: '#F2FAF5' },
    { id: 'plum', name: 'Слива', category: 'Градиенты', bg: 'linear-gradient(145deg,#41295A,#2F0743)', color: '#F6F0FA' },
  ];
  const backgroundMap = Object.fromEntries(backgrounds.map((item) => [item.id, item]));
  const frames = [
    { id: 'none', label: 'Без рамки' },
    { id: 'thin', label: 'Тонкая' },
    { id: 'double', label: 'Двойная' },
    { id: 'dashed', label: 'Пунктир' },
    { id: 'corners', label: 'Уголки' },
    { id: 'classic', label: 'Классическая' },
    { id: 'gold', label: 'Золотая' },
    { id: 'passepartout', label: 'Паспарту' },
    { id: 'vintage', label: 'Винтажная' },
    { id: 'shadow', label: 'Тень' },
    { id: 'rounded', label: 'Скруглённая' },
    { id: 'dotted', label: 'Точечная' },
  ];
  const frameColors = [
    { id: '#1C1F24', label: 'Чёрный' },
    { id: '#C8A252', label: 'Золотой' },
    { id: '#8C6239', label: 'Бронза' },
    { id: '#FFFFFF', label: 'Белый' },
    { id: '#4A4E57', label: 'Графит' },
    { id: '#6B2135', label: 'Бордовый' },
    { id: '#1B5E4B', label: 'Изумрудный' },
    { id: '#1E3A5F', label: 'Синий' },
  ];
  const fontCategories = ['Все', 'Засечки', 'Рукописные', 'Современные', 'Декоративные'];
  const fonts = [
    { id: 'cormorant', name: 'Cormorant Garamond', category: 'Засечки', family: "'Cormorant Garamond', serif" },
    { id: 'playfair', name: 'Playfair Display', category: 'Засечки', family: "'Playfair Display', serif" },
    { id: 'lora', name: 'Lora', category: 'Засечки', family: "'Lora', serif" },
    { id: 'robotoslab', name: 'Roboto Slab', category: 'Засечки', family: "'Roboto Slab', serif" },
    { id: 'merri', name: 'Merriweather', category: 'Засечки', family: "'Merriweather', serif" },
    { id: 'ptserif', name: 'PT Serif', category: 'Засечки', family: "'PT Serif', serif" },
    { id: 'ebgaramond', name: 'EB Garamond', category: 'Засечки', family: "'EB Garamond', serif" },
    { id: 'marck', name: 'Marck Script', category: 'Рукописные', family: "'Marck Script', cursive" },
    { id: 'badscript', name: 'Bad Script', category: 'Рукописные', family: "'Bad Script', cursive" },
    { id: 'caveat', name: 'Caveat', category: 'Рукописные', family: "'Caveat', cursive" },
    { id: 'neucha', name: 'Neucha', category: 'Рукописные', family: "'Neucha', cursive" },
    { id: 'pacifico', name: 'Pacifico', category: 'Рукописные', family: "'Pacifico', cursive" },
    { id: 'comfortaa', name: 'Comfortaa', category: 'Современные', family: "'Comfortaa', cursive" },
    { id: 'montserrat', name: 'Montserrat', category: 'Современные', family: "'Montserrat', sans-serif" },
    { id: 'poiret', name: 'Poiret One', category: 'Современные', family: "'Poiret One', sans-serif" },
    { id: 'kelly', name: 'Kelly Slab', category: 'Декоративные', family: "'Kelly Slab', serif" },
    { id: 'lobster', name: 'Lobster', category: 'Декоративные', family: "'Lobster', cursive" },
    { id: 'amatic', name: 'Amatic SC', category: 'Декоративные', family: "'Amatic SC', cursive" },
    { id: 'ruslan', name: 'Ruslan Display', category: 'Декоративные', family: "'Ruslan Display', serif" },
    { id: 'yeseva', name: 'Yeseva One', category: 'Декоративные', family: "'Yeseva One', serif" },
  ];
  const fontMap = Object.fromEntries(fonts.map((item) => [item.id, item]));
  const alignments = [
    { id: 'left', label: 'Слева' },
    { id: 'center', label: 'По центру' },
    { id: 'right', label: 'Справа' },
  ];
  let customBackground = null;
  if (customBackgroundInput.value) {
    try {
      customBackground = JSON.parse(customBackgroundInput.value);
    } catch (error) {
      console.error('Не удалось прочитать параметры пользовательского фона.', error);
    }
  }

  const state = {
    format: postTypeInput.value || 'poem',
    theme: themeInput.value || 'parchment',
    customBackground,
    frame: frameInput.value || 'none',
    frameColor: frameColorInput.value || '#1C1F24',
    font: fontInput.value || 'cormorant',
    align: alignInput.value || 'left',
    titleAlign: titleAlignInput.value || 'center',
    authorAlign: authorAlignInput.value || 'left',
    fontSize: Number(sizeInput.value || 19),
    titleFontSize: Number(titleSizeInput.value || 23),
    authorFontSize: Number(authorSizeInput.value || 14),
  };
  let backgroundCategory = 'Все';
  let fontCategory = 'Все';
  let activeAlignTarget = 'body';
  let activeSizeTarget = 'body';
  let customBackgroundOpen = Boolean(state.customBackground);
  let activeInlineTool = null;
  const recentBackgrounds = ['parchment', 'night', 'sakura', 'emerald', 'minimal', 'sunset', 'graphite', 'ivory', 'lavender', 'amber'];
  const recentFrames = ['none', 'thin', 'double', 'corners', 'classic', 'gold', 'dashed', 'passepartout', 'vintage', 'shadow'];
  const recentFonts = ['cormorant', 'playfair', 'lora', 'marck', 'badscript', 'caveat', 'ptserif', 'montserrat', 'lobster', 'yeseva'];
  const moreIcon = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg>';
  const styleTargets = [
    { id: 'title', label: 'Заголовок' },
    { id: 'body', label: 'Текст' },
    { id: 'author', label: 'Автор' },
  ];

  function pushRecent(list, id) {
    const updated = [id, ...list.filter((value) => value !== id)].slice(0, 10);
    list.splice(0, list.length, ...updated);
  }

  function applyCard() {
    card.className = `editor-card theme-${state.theme} frame-${state.frame}`;
    card.style.background = state.customBackground
      ? state.customBackground.mode === 'gradient'
        ? `linear-gradient(${state.customBackground.angle}deg, ${state.customBackground.c1}, ${state.customBackground.c2})`
        : state.customBackground.c1
      : '';
    card.style.color = state.customBackground
      ? state.customBackground.textColor
      : '';
    card.style.setProperty('--fc', state.frameColor);

    titleInput.className = `input editor-title-input font-${state.font}`;
    textInput.className = `input editor-text-input font-${state.font}`;
    titleInput.style.textAlign = state.titleAlign;
    textInput.style.textAlign = state.align;
    authorInput.style.textAlign = state.authorAlign;
    titleInput.style.fontSize = `${state.titleFontSize}px`;
    textInput.style.fontSize = `${state.fontSize}px`;
    authorInput.style.fontSize = `${state.authorFontSize}px`;
    authorInput.style.fontFamily = fontMap[state.font]?.family || fontMap.cormorant.family;

    const selectedFormat = formatMap[state.format] || formatMap.poem;
    const formatButton = $('#formatBadgeBtn');
    formatButton.className = `format-badge ${selectedFormat.badge}`;
    $('#formatBadgeLabel').textContent = `${selectedFormat.icon}${selectedFormat.label}`;

    postTypeInput.value = state.format;
    themeInput.value = state.theme;
    fontInput.value = state.font;
    alignInput.value = state.align;
    titleAlignInput.value = state.titleAlign;
    authorAlignInput.value = state.authorAlign;
    sizeInput.value = state.fontSize;
    titleSizeInput.value = state.titleFontSize;
    authorSizeInput.value = state.authorFontSize;
    frameInput.value = state.frame;
    frameColorInput.value = state.frameColor;
    customBackgroundInput.value = state.customBackground
      ? JSON.stringify(state.customBackground)
      : '';
    $('#font-size-value').textContent = `${getFontSize(activeSizeTarget)} px`;
  }

  function getAlignment(target) {
    if (target === 'title') return state.titleAlign;
    if (target === 'author') return state.authorAlign;
    return state.align;
  }

  function setAlignment(target, value) {
    if (target === 'title') state.titleAlign = value;
    else if (target === 'author') state.authorAlign = value;
    else state.align = value;
  }

  function getFontSize(target) {
    if (target === 'title') return state.titleFontSize;
    if (target === 'author') return state.authorFontSize;
    return state.fontSize;
  }

  function setFontSize(target, value) {
    if (target === 'title') state.titleFontSize = value;
    else if (target === 'author') state.authorFontSize = value;
    else state.fontSize = value;
  }

  function renderFormatPopover() {
    const popover = $('#formatPopover');
    popover.innerHTML = formats.map((format) => `
      <button type="button" role="menuitem" class="format-pop-item ${state.format === format.id ? 'active' : ''}" data-format="${format.id}">
        ${format.icon}${format.label}
      </button>
    `).join('');
    $$('[data-format]', popover).forEach((button) => {
      button.addEventListener('click', () => {
        state.format = button.dataset.format;
        applyCard();
        closeFormatPopover();
        renderFormatPopover();
      });
    });
  }

  function toggleFormatPopover() {
    const popover = $('#formatPopover');
    const open = popover.classList.toggle('open');
    $('#formatBadgeBtn').setAttribute('aria-expanded', String(open));
    if (open) renderFormatPopover();
  }

  function closeFormatPopover() {
    $('#formatPopover').classList.remove('open');
    $('#formatBadgeBtn').setAttribute('aria-expanded', 'false');
  }

  function openSheet(id) {
    closeFormatPopover();
    $(`#${id}`).classList.add('open');
  }

  function closeSheet(id) {
    $(`#${id}`).classList.remove('open');
  }

  function renderQuickBackgrounds() {
    const row = $('#quickBgRow');
    const items = recentBackgrounds.map((id) => backgroundMap[id]).filter(Boolean);
    row.innerHTML = `
      <button type="button" class="quick-bg-item ${state.customBackground ? 'active' : ''}" id="quickCustomBgBtn" aria-label="Свой фон">
        <span class="quick-bg-swatch quick-bg-swatch--custom">+</span><span>Свой</span>
      </button>
      ${items.map((background) => `
        <button type="button" class="quick-bg-item ${!state.customBackground && state.theme === background.id ? 'active' : ''}" data-quick-bg="${background.id}" aria-label="Фон ${background.name}">
          <span class="quick-bg-swatch" style="background:${background.bg};"></span><span>${background.name}</span>
        </button>
      `).join('')}
      <button type="button" class="quick-more-btn" id="quickBgMoreBtn">${moreIcon}<span>Больше</span></button>
    `;

    $('#quickCustomBgBtn').addEventListener('click', () => {
      if (!state.customBackground) {
        state.customBackground = {
          mode: 'gradient',
          c1: '#FDF9F1',
          c2: '#E8D7B9',
          angle: 145,
          textColor: '#1C1F24',
        };
      }
      customBackgroundOpen = true;
      renderBackgroundSheet();
      openSheet('bgSheet');
      applyCard();
    });
    $$('[data-quick-bg]', row).forEach((button) => {
      button.addEventListener('click', () => selectBackground(button.dataset.quickBg));
    });
    $('#quickBgMoreBtn').addEventListener('click', () => {
      renderBackgroundSheet();
      openSheet('bgSheet');
    });
  }

  function renderCustomBackgroundPanel() {
    const panel = $('#customBgPanel');
    panel.classList.toggle('open', customBackgroundOpen);
    if (!customBackgroundOpen) return;
    if (!state.customBackground) {
      state.customBackground = {
        mode: 'gradient',
        c1: '#FDF9F1',
        c2: '#E8D7B9',
        angle: 145,
        textColor: '#1C1F24',
      };
    }
    const custom = state.customBackground;
    $('#customModeSolid').classList.toggle('active', custom.mode === 'solid');
    $('#customModeGrad').classList.toggle('active', custom.mode === 'gradient');
    $('#customColor1').value = custom.c1;
    $('#customColor2').value = custom.c2 || custom.c1;
    $('#customColor2').style.display = custom.mode === 'gradient' ? 'block' : 'none';
    $('#customAngleRow').style.display = custom.mode === 'gradient' ? 'flex' : 'none';
    $('#customAngle').value = custom.angle ?? 145;
    $('#customAngleVal').textContent = `${custom.angle ?? 145}°`;
    $('#customTextColor').value = custom.textColor;
  }

  function renderBackgroundSheet() {
    const tabs = $('#bgTabs');
    tabs.innerHTML = backgroundCategories.map((category) => `
      <button type="button" class="cat-pill ${backgroundCategory === category ? 'active' : ''}" data-bg-category="${category}">${category}</button>
    `).join('');
    $$('[data-bg-category]', tabs).forEach((button) => {
      button.addEventListener('click', () => {
        backgroundCategory = button.dataset.bgCategory;
        renderBackgroundSheet();
      });
    });
    renderCustomBackgroundPanel();
    const items = backgroundCategory === 'Все'
      ? backgrounds
      : backgrounds.filter((background) => background.category === backgroundCategory);
    const grid = $('#bgGrid');
    grid.innerHTML = `
      <button type="button" class="bg-item ${customBackgroundOpen || state.customBackground ? 'active' : ''}" id="openCustomBgBtn" aria-label="Настроить свой фон">
        <span class="bg-swatch bg-swatch--custom">+</span><span>+ Свой</span>
      </button>
      ${items.map((background) => `
        <button type="button" class="bg-item ${!state.customBackground && state.theme === background.id ? 'active' : ''}" data-bg="${background.id}">
          <span class="bg-swatch" style="background:${background.bg};"></span><span>${background.name}</span>
        </button>
      `).join('')}
    `;
    $('#openCustomBgBtn').addEventListener('click', () => {
      customBackgroundOpen = !customBackgroundOpen;
      if (customBackgroundOpen && !state.customBackground) {
        state.customBackground = {
          mode: 'gradient',
          c1: '#FDF9F1',
          c2: '#E8D7B9',
          angle: 145,
          textColor: '#1C1F24',
        };
      }
      renderBackgroundSheet();
      applyCard();
    });
    $$('[data-bg]', grid).forEach((button) => {
      button.addEventListener('click', () => selectBackground(button.dataset.bg));
    });
  }

  function selectBackground(id) {
    state.theme = id;
    state.customBackground = null;
    customBackgroundOpen = false;
    pushRecent(recentBackgrounds, id);
    renderQuickBackgrounds();
    renderBackgroundSheet();
    applyCard();
  }

  function updateCustomBackground() {
    applyCard();
  }

  function renderQuickFrames() {
    const row = $('#quickFrameRow');
    const items = recentFrames.map((id) => frames.find((frame) => frame.id === id)).filter(Boolean);
    row.innerHTML = `
      <button type="button" class="quick-bg-item" id="quickCustomFrameBtn" aria-label="Свой цвет рамки">
        <span class="quick-bg-swatch quick-bg-swatch--custom">+</span><span>Свой цвет</span>
      </button>
      ${items.map((frame) => `
        <button type="button" class="quick-frame-item ${state.frame === frame.id ? 'active' : ''}" data-quick-frame="${frame.id}" aria-label="Рамка ${frame.label}">
          <span class="quick-frame-mini frame-${frame.id}" style="--fc:${state.frameColor};">Аа</span><span>${frame.label}</span>
        </button>
      `).join('')}
      <button type="button" class="quick-more-btn" id="quickFrameMoreBtn">${moreIcon}<span>Больше</span></button>
    `;
    $('#quickCustomFrameBtn').addEventListener('click', () => {
      renderFrameSheet();
      openSheet('frameSheet');
    });
    $$('[data-quick-frame]', row).forEach((button) => {
      button.addEventListener('click', () => selectFrame(button.dataset.quickFrame));
    });
    $('#quickFrameMoreBtn').addEventListener('click', () => {
      renderFrameSheet();
      openSheet('frameSheet');
    });
  }

  function renderFrameSheet() {
    const colorDots = $('#frameColorDots');
    $('#customFrameColor').value = state.frameColor;
    colorDots.innerHTML = frameColors.map((color) => `
      <button type="button" class="color-dot ${state.frameColor.toLowerCase() === color.id.toLowerCase() ? 'active' : ''}" data-frame-color="${color.id}" title="${color.label}" aria-label="Цвет рамки ${color.label}" style="background:${color.id};"></button>
    `).join('');
    $$('[data-frame-color]', colorDots).forEach((button) => {
      button.addEventListener('click', () => {
        state.frameColor = button.dataset.frameColor;
        renderQuickFrames();
        renderFrameSheet();
        applyCard();
      });
    });
    const grid = $('#frameGrid');
    grid.innerHTML = frames.map((frame) => `
      <button type="button" class="frame-btn ${state.frame === frame.id ? 'active' : ''}" data-frame="${frame.id}">
        <span class="frame-mini frame-${frame.id}" style="--fc:${state.frameColor};">Аа</span><span>${frame.label}</span>
      </button>
    `).join('');
    $$('[data-frame]', grid).forEach((button) => {
      button.addEventListener('click', () => selectFrame(button.dataset.frame));
    });
  }

  function selectFrame(id) {
    state.frame = id;
    pushRecent(recentFrames, id);
    renderQuickFrames();
    renderFrameSheet();
    applyCard();
  }

  function renderQuickFonts() {
    const row = $('#quickFontRow');
    const items = recentFonts.map((id) => fontMap[id]).filter(Boolean);
    row.innerHTML = `
      ${items.map((font) => `
        <button type="button" class="quick-font-pill ${state.font === font.id ? 'active' : ''}" data-quick-font="${font.id}" style="font-family:${font.family};">${font.name.split(' ')[0]}</button>
      `).join('')}
      <button type="button" class="quick-more-btn" id="quickFontMoreBtn">${moreIcon}<span>Больше</span></button>
    `;
    $$('[data-quick-font]', row).forEach((button) => {
      button.addEventListener('click', () => selectFont(button.dataset.quickFont));
    });
    $('#quickFontMoreBtn').addEventListener('click', () => {
      renderFontSheet();
      openSheet('fontSheet');
    });
  }

  function renderFontSheet() {
    const tabs = $('#fontTabs');
    tabs.innerHTML = fontCategories.map((category) => `
      <button type="button" class="cat-pill ${fontCategory === category ? 'active' : ''}" data-font-category="${category}">${category}</button>
    `).join('');
    $$('[data-font-category]', tabs).forEach((button) => {
      button.addEventListener('click', () => {
        fontCategory = button.dataset.fontCategory;
        renderFontSheet();
      });
    });
    const items = fontCategory === 'Все'
      ? fonts
      : fonts.filter((font) => font.category === fontCategory);
    const list = $('#fontList');
    list.innerHTML = items.map((font) => `
      <button type="button" class="font-row ${state.font === font.id ? 'active' : ''}" data-font="${font.id}">
        <span class="font-row-meta"><span>${font.name}</span><span>${font.category}</span></span>
        <span class="font-row-sample font-${font.id}">Тишина звучит в каждой строке</span>
      </button>
    `).join('');
    $$('[data-font]', list).forEach((button) => {
      button.addEventListener('click', () => selectFont(button.dataset.font));
    });
  }

  function selectFont(id) {
    state.font = id;
    pushRecent(recentFonts, id);
    renderQuickFonts();
    renderFontSheet();
    applyCard();
  }

  function renderAlignOptions() {
    const wrap = $('#alignOptions');
    wrap.innerHTML = alignments.map((alignment) => `
      <button type="button" class="tool-chip ${getAlignment(activeAlignTarget) === alignment.id ? 'active' : ''}" data-align="${alignment.id}">${alignment.label}</button>
    `).join('');
    $$('[data-align]', wrap).forEach((button) => {
      button.addEventListener('click', () => {
        setAlignment(activeAlignTarget, button.dataset.align);
        renderAlignOptions();
        applyCard();
      });
    });
  }

  function renderAlignTargets() {
    const wrap = $('#alignTargets');
    wrap.innerHTML = styleTargets.map((target) => `
      <button type="button" class="control-target ${activeAlignTarget === target.id ? 'active' : ''}" data-align-target="${target.id}">${target.label}</button>
    `).join('');
    $$('[data-align-target]', wrap).forEach((button) => {
      button.addEventListener('click', () => {
        activeAlignTarget = button.dataset.alignTarget;
        renderAlignTargets();
        renderAlignOptions();
      });
    });
  }

  function renderSizeTargets() {
    const wrap = $('#sizeTargets');
    wrap.innerHTML = styleTargets.map((target) => `
      <button type="button" class="control-target ${activeSizeTarget === target.id ? 'active' : ''}" data-size-target="${target.id}">${target.label}</button>
    `).join('');
    $$('[data-size-target]', wrap).forEach((button) => {
      button.addEventListener('click', () => {
        activeSizeTarget = button.dataset.sizeTarget;
        renderSizeTargets();
        renderSizeControl();
      });
    });
  }

  function renderSizeControl() {
    const target = styleTargets.find((item) => item.id === activeSizeTarget);
    const value = getFontSize(activeSizeTarget);
    $('#font-size-range').value = value;
    $('#font-size-target-label').textContent = target.label;
    $('#font-size-value').textContent = `${value} px`;
  }

  function toggleInlinePanel(tool) {
    activeInlineTool = activeInlineTool === tool ? null : tool;
    $$('.toolbar-tab').forEach((button) => {
      button.classList.toggle('active', button.dataset.tool === activeInlineTool);
      button.setAttribute('aria-selected', String(button.dataset.tool === activeInlineTool));
    });
    $$('[data-tool-panel]').forEach((panel) => {
      panel.classList.toggle('open', panel.dataset.toolPanel === activeInlineTool);
    });
    if (activeInlineTool === 'bg') renderQuickBackgrounds();
    if (activeInlineTool === 'frame') renderQuickFrames();
    if (activeInlineTool === 'font') renderQuickFonts();
    closeFormatPopover();
  }

  function updateTitleCounter() {
    const length = titleDetail.value.trim().length;
    const counter = $('#title-counter');
    counter.textContent = `${length} / 60`;
    counter.style.color = length > 60 ? 'var(--danger)' : 'var(--muted)';
    $('#title-error').classList.toggle('visible', length > 60);
  }

  function openStep2() {
    if (!textInput.value.trim()) {
      $('#textError').classList.add('visible');
      textInput.focus();
      return;
    }
    $('#textError').classList.remove('visible');
    titleDetail.value = titleInput.value;
    updateTitleCounter();
    step1.hidden = true;
    step2.hidden = false;
    titleDetail.focus();
  }

  function closeStep2() {
    titleInput.value = titleDetail.value;
    step2.hidden = true;
    step1.hidden = false;
    titleInput.focus();
  }

  $('#formatBadgeBtn').addEventListener('click', (event) => {
    event.stopPropagation();
    toggleFormatPopover();
  });
  document.addEventListener('click', (event) => {
    if (!event.target.closest('#formatBadgeBtn') && !event.target.closest('#formatPopover')) {
      closeFormatPopover();
    }
  });
  card.addEventListener('click', (event) => {
    if (!event.target.closest('#formatBadgeBtn') && !event.target.closest('#formatPopover')) {
      closeFormatPopover();
    }
  });

  $$('.toolbar-tab').forEach((button) => {
    button.addEventListener('click', () => toggleInlinePanel(button.dataset.tool));
  });
  $('#font-size-range').addEventListener('input', (event) => {
    setFontSize(activeSizeTarget, Number(event.target.value));
    renderSizeControl();
    applyCard();
  });
  $('#customFrameColor').addEventListener('input', (event) => {
    state.frameColor = event.target.value;
    renderQuickFrames();
    renderFrameSheet();
    applyCard();
  });
  $('#editor-step-1 .editor-next').addEventListener('click', openStep2);
  $('#details-back').addEventListener('click', closeStep2);
  titleDetail.addEventListener('input', updateTitleCounter);
  textInput.addEventListener('input', () => {
    if (textInput.value.trim()) $('#textError').classList.remove('visible');
  });
  form.addEventListener('submit', () => {
    titleInput.value = titleDetail.value;
  });

  $('#customModeSolid').addEventListener('click', () => {
    if (!state.customBackground) return;
    state.customBackground.mode = 'solid';
    renderCustomBackgroundPanel();
    applyCard();
  });
  $('#customModeGrad').addEventListener('click', () => {
    if (!state.customBackground) return;
    state.customBackground.mode = 'gradient';
    renderCustomBackgroundPanel();
    applyCard();
  });
  $('#customColor1').addEventListener('input', (event) => {
    if (!state.customBackground) return;
    state.customBackground.c1 = event.target.value;
    updateCustomBackground();
  });
  $('#customColor2').addEventListener('input', (event) => {
    if (!state.customBackground) return;
    state.customBackground.c2 = event.target.value;
    updateCustomBackground();
  });
  $('#customAngle').addEventListener('input', (event) => {
    if (!state.customBackground) return;
    state.customBackground.angle = Number(event.target.value);
    $('#customAngleVal').textContent = `${state.customBackground.angle}°`;
    updateCustomBackground();
  });
  $('#customTextColor').addEventListener('input', (event) => {
    if (!state.customBackground) return;
    state.customBackground.textColor = event.target.value;
    updateCustomBackground();
  });

  [
    ['bgSheet', 'closeBgSheetBtn'],
    ['frameSheet', 'closeFrameSheetBtn'],
    ['fontSheet', 'closeFontSheetBtn'],
  ].forEach(([sheetId, closeId]) => {
    $(`#${closeId}`).addEventListener('click', () => closeSheet(sheetId));
    $(`#${sheetId}`).addEventListener('click', (event) => {
      if (event.target.id === sheetId) closeSheet(sheetId);
    });
  });
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    ['bgSheet', 'frameSheet', 'fontSheet'].forEach(closeSheet);
    closeFormatPopover();
  });

  renderFormatPopover();
  renderQuickBackgrounds();
  renderQuickFrames();
  renderQuickFonts();
  renderAlignTargets();
  renderAlignOptions();
  renderSizeTargets();
  renderSizeControl();
  applyCard();
})();
