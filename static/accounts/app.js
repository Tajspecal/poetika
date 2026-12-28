(() => {
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

  const languageSelect = $('#language-select');
  if (languageSelect) {
    languageSelect.addEventListener('change', () => {
      languageSelect.closest('form')?.submit();
    });
  }

  const clearCacheButton = $('#clear-cache');
  if (clearCacheButton) {
    clearCacheButton.addEventListener('click', async () => {
      clearCacheButton.disabled = true;
      const label = $('strong', clearCacheButton);
      const description = $('small', clearCacheButton);
      try {
        if ('caches' in window) {
          const cacheNames = await caches.keys();
          await Promise.all(cacheNames.map((name) => caches.delete(name)));
        }
        if ('serviceWorker' in navigator) {
          const registrations = await navigator.serviceWorker.getRegistrations();
          await Promise.all(registrations.map((registration) => registration.unregister()));
        }
        if (description) description.textContent = 'Кэш приложения очищен';
        if (label) label.textContent = 'Кэш очищен';
        window.setTimeout(() => window.location.reload(), 500);
      } catch (error) {
        console.error('Не удалось очистить кэш приложения:', error);
        clearCacheButton.disabled = false;
        if (description) description.textContent = 'Не удалось очистить кэш';
      }
    });
  }

  const postDeleteForm = $('#post-delete-form');
  if (postDeleteForm) {
    postDeleteForm.addEventListener('submit', (event) => {
      if (!window.confirm('Удалить эту публикацию? Это действие нельзя отменить.')) {
        event.preventDefault();
      }
    });
  }

  $$('[data-password]').forEach((box) => {
    const input = $('input', box);
    if (!input) return;

    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'field__toggle';
    button.setAttribute('aria-label', 'Показать пароль');
    button.setAttribute('aria-pressed', 'false');
    button.innerHTML =
      '<svg class="eye-on" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>' +
      '<svg class="eye-off" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/><path d="m3 3 18 18"/></svg>';
    button.addEventListener('click', () => {
      const visible = input.type === 'password';
      input.type = visible ? 'text' : 'password';
      button.setAttribute('aria-pressed', String(visible));
      button.setAttribute('aria-label', visible ? 'Скрыть пароль' : 'Показать пароль');
    });
    box.appendChild(button);
  });

  const bio = $('#id_bio');
  const bioCounter = $('#edit-bio-counter');
  if (bio && bioCounter) {
    const updateCounter = () => {
      bioCounter.textContent = `${bio.value.length} / 160`;
    };
    bio.addEventListener('input', updateCounter);
    updateCounter();
  }

  const nameInput = $('#id_name');
  const avatarColor = $('#id_avatar_color');
  let avatarPreview = $('#edit-avatar');
  const avatarUpload = $('#id_avatar');
  const avatarClear = $('#avatar-clear_id');
  const avatarRemoveTrigger = $('#avatar-remove-trigger');
  const avatarUploadError = $('#avatar-upload-error');
  const avatarEditTrigger = $('#avatar-edit-trigger');
  const cropModal = $('#avatar-crop-modal');
  const cropViewport = $('#avatar-crop-viewport');
  const cropImage = $('#avatar-crop-image');
  const cropZoom = $('#avatar-crop-zoom');
  const cropApply = $('#avatar-crop-apply');
  const cropCancel = $('#avatar-crop-cancel');
  const cropError = $('#avatar-crop-error');
  const originalAvatarSource = avatarPreview?.dataset.originalSrc;
  let avatarObjectUrl = null;
  let appliedAvatarFile = null;
  let cropSourceUrl = null;
  let cropFile = null;
  let cropState = null;
  let cropDrag = null;
  let cropReturnFocus = null;
  let cropSession = 0;
  const colorButtons = $$('.swatch[data-color]');

  function initials(value) {
    return value.trim().split(/\s+/).slice(0, 2).map((word) => word[0]?.toUpperCase() || '').join('') || '?';
  }

  function replaceAvatarPreview(element) {
    const currentPreview = $('#edit-avatar');
    if (currentPreview) currentPreview.replaceWith(element);
    avatarPreview = element;
  }

  function showInitialsAvatar(color) {
    if (avatarPreview.tagName !== 'DIV') {
      const avatar = document.createElement('div');
      avatar.className = 'avatar avatar--md';
      avatar.id = 'edit-avatar';
      avatar.setAttribute('aria-hidden', 'true');
      replaceAvatarPreview(avatar);
    }
    avatarPreview.textContent = initials(nameInput.value);
    avatarPreview.style.background = `var(--avatar-${color})`;
  }

  function showAvatarImage(source, originalSource) {
    if (avatarPreview.tagName === 'IMG' && avatarPreview.src === source) return;
    const image = document.createElement('img');
    image.className = 'avatar avatar--md';
    image.id = 'edit-avatar';
    image.alt = originalSource ? 'Текущий аватар' : 'Предпросмотр аватара';
    image.src = source;
    if (originalSource) image.dataset.originalSrc = originalSource;
    replaceAvatarPreview(image);
  }

  function updateAvatarPreview() {
    if (!avatarPreview || !nameInput) return;
    const color = avatarColor?.value || '1';
    colorButtons.forEach((button) => {
      button.setAttribute('aria-pressed', String(button.dataset.color === color));
    });
    if (avatarClear && avatarRemoveTrigger) {
      avatarRemoveTrigger.textContent = avatarClear.checked ? 'Вернуть фото' : 'Удалить фото';
      avatarRemoveTrigger.setAttribute('aria-pressed', String(avatarClear.checked));
    }

    const file = avatarUpload?.files?.[0];
    if (file) {
      if (file.type.startsWith('image/')) {
        avatarObjectUrl = avatarObjectUrl || URL.createObjectURL(file);
        showAvatarImage(avatarObjectUrl);
      }
      return;
    }
    if (!originalAvatarSource) {
      showInitialsAvatar(color);
    } else {
      showAvatarImage(originalAvatarSource, originalAvatarSource);
    }
  }

  function setAvatarInputFile(file) {
    const transfer = new DataTransfer();
    if (file) transfer.items.add(file);
    avatarUpload.files = transfer.files;
  }

  function setCropError(message) {
    if (!cropError) return;
    cropError.textContent = message;
    cropError.hidden = !message;
  }

  function renderCropImagePosition() {
    if (!cropState || !cropImage) return;
    const size = cropState.viewSize;
    const imageWidth = cropState.naturalWidth * cropState.scale;
    const imageHeight = cropState.naturalHeight * cropState.scale;
    cropState.x = Math.min(0, Math.max(size - imageWidth, cropState.x));
    cropState.y = Math.min(0, Math.max(size - imageHeight, cropState.y));
    cropState.imageWidth = imageWidth;
    cropState.imageHeight = imageHeight;
    cropImage.style.width = `${imageWidth}px`;
    cropImage.style.height = `${imageHeight}px`;
    cropImage.style.left = `${cropState.x}px`;
    cropImage.style.top = `${cropState.y}px`;
  }

  function layoutCropImage() {
    if (!cropState || !cropViewport || !cropZoom) return;
    const size = cropViewport.clientWidth;
    const focusX = cropState.scale
      ? (cropState.viewSize / 2 - cropState.x) / cropState.scale
      : cropState.naturalWidth / 2;
    const focusY = cropState.scale
      ? (cropState.viewSize / 2 - cropState.y) / cropState.scale
      : cropState.naturalHeight / 2;
    const baseScale = Math.max(
      size / cropState.naturalWidth,
      size / cropState.naturalHeight,
    );
    cropState.viewSize = size;
    cropState.scale = baseScale * Number(cropZoom.value || 1);
    cropState.x = size / 2 - focusX * cropState.scale;
    cropState.y = size / 2 - focusY * cropState.scale;
    renderCropImagePosition();
  }

  function closeAvatarCropper() {
    if (!cropModal) return;
    cropSession += 1;
    cropModal.hidden = true;
    if (cropSourceUrl) URL.revokeObjectURL(cropSourceUrl);
    cropSourceUrl = null;
    cropFile = null;
    cropState = null;
    cropDrag = null;
    if (cropImage) {
      cropImage.onload = null;
      cropImage.onerror = null;
      cropImage.removeAttribute('src');
    }
    if (cropReturnFocus && typeof cropReturnFocus.focus === 'function') {
      cropReturnFocus.focus();
    }
  }

  function cancelAvatarCrop() {
    setAvatarInputFile(appliedAvatarFile);
    updateAvatarPreview();
    closeAvatarCropper();
  }

  function openAvatarCropper(file) {
    if (!cropModal || !cropImage || !cropViewport || !cropApply || !cropZoom) return;
    cropSession += 1;
    cropFile = file;
    cropReturnFocus = avatarEditTrigger || document.activeElement;
    cropModal.hidden = false;
    cropApply.disabled = true;
    setCropError('');
    if (avatarUploadError) avatarUploadError.hidden = true;
    cropImage.onload = () => {
      cropState = {
        naturalWidth: cropImage.naturalWidth,
        naturalHeight: cropImage.naturalHeight,
        scale: 0,
        x: 0,
        y: 0,
        viewSize: cropViewport.clientWidth,
      };
      cropZoom.value = '1';
      layoutCropImage();
      cropApply.disabled = false;
    };
    cropImage.onerror = () => {
      cropState = null;
      cropApply.disabled = true;
      setCropError('Не удалось открыть это изображение. Выберите другое фото.');
    };
    cropSourceUrl = URL.createObjectURL(file);
    cropImage.src = cropSourceUrl;
    cropCancel?.focus();
  }

  if (nameInput && avatarPreview) {
    nameInput.addEventListener('input', updateAvatarPreview);
    updateAvatarPreview();
  }

  colorButtons.forEach((button) => {
    button.addEventListener('click', () => {
      if (avatarColor) avatarColor.value = button.dataset.color;
      updateAvatarPreview();
    });
  });

  avatarRemoveTrigger?.addEventListener('click', () => {
    if (!avatarClear) return;
    avatarClear.checked = !avatarClear.checked;
    updateAvatarPreview();
  });

  avatarEditTrigger?.addEventListener('click', () => avatarUpload?.click());
  avatarUpload?.addEventListener('change', () => {
    const file = avatarUpload.files?.[0];
    if (!file) {
      updateAvatarPreview();
      return;
    }
    if (file.type && !file.type.startsWith('image/')) {
      setAvatarInputFile(appliedAvatarFile);
      updateAvatarPreview();
      if (avatarUploadError) {
        avatarUploadError.textContent = 'Выберите файл изображения.';
        avatarUploadError.hidden = false;
      }
      return;
    }
    openAvatarCropper(file);
  });

  cropZoom?.addEventListener('input', layoutCropImage);
  cropViewport?.addEventListener('pointerdown', (event) => {
    if (!cropState) return;
    event.preventDefault();
    cropDrag = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      x: cropState.x,
      y: cropState.y,
    };
    cropViewport.setPointerCapture(event.pointerId);
    cropViewport.classList.add('is-dragging');
  });
  cropViewport?.addEventListener('pointermove', (event) => {
    if (!cropDrag || !cropState || cropDrag.pointerId !== event.pointerId) return;
    cropState.x = cropDrag.x + event.clientX - cropDrag.startX;
    cropState.y = cropDrag.y + event.clientY - cropDrag.startY;
    renderCropImagePosition();
  });
  function stopCropDrag(event) {
    if (!cropDrag || cropDrag.pointerId !== event.pointerId) return;
    cropDrag = null;
    cropViewport?.classList.remove('is-dragging');
    if (cropViewport?.hasPointerCapture(event.pointerId)) {
      cropViewport.releasePointerCapture(event.pointerId);
    }
  }
  cropViewport?.addEventListener('pointerup', stopCropDrag);
  cropViewport?.addEventListener('pointercancel', stopCropDrag);
  window.addEventListener('resize', () => {
    if (cropModal && !cropModal.hidden) layoutCropImage();
  });

  cropApply?.addEventListener('click', () => {
    if (!cropState || !cropImage || !cropFile || !avatarUpload) return;
    const session = cropSession;
    const canvas = document.createElement('canvas');
    canvas.width = 144;
    canvas.height = 144;
    const context = canvas.getContext('2d');
    if (!context) {
      setCropError('Не удалось обработать фото. Попробуйте выбрать другое.');
      return;
    }
    const sourceSize = cropState.viewSize / cropState.scale;
    context.drawImage(
      cropImage,
      -cropState.x / cropState.scale,
      -cropState.y / cropState.scale,
      sourceSize,
      sourceSize,
      0,
      0,
      canvas.width,
      canvas.height,
    );
    cropApply.disabled = true;
    canvas.toBlob((blob) => {
      if (session !== cropSession) return;
      if (!blob) {
        cropApply.disabled = false;
        setCropError('Не удалось обработать фото. Попробуйте выбрать другое.');
        return;
      }
      const baseName = cropFile.name.replace(/\.[^.]+$/, '') || 'avatar';
      const croppedFile = new File([blob], `${baseName}-cropped.jpg`, {
        type: 'image/jpeg',
        lastModified: Date.now(),
      });
      try {
        setAvatarInputFile(croppedFile);
      } catch {
        cropApply.disabled = false;
        setCropError('Браузер не поддерживает кадрирование фото. Обновите браузер и попробуйте снова.');
        return;
      }
      if (avatarObjectUrl) URL.revokeObjectURL(avatarObjectUrl);
      avatarObjectUrl = URL.createObjectURL(croppedFile);
      appliedAvatarFile = croppedFile;
      if (avatarClear) avatarClear.checked = false;
      updateAvatarPreview();
      closeAvatarCropper();
    }, 'image/jpeg', 0.72);
  });
  cropCancel?.addEventListener('click', cancelAvatarCrop);
  cropModal?.addEventListener('click', (event) => {
    if (event.target === cropModal) cancelAvatarCrop();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && cropModal && !cropModal.hidden) {
      cancelAvatarCrop();
    }
  });

  const profileFilters = $$('.profile-tabs [data-profile-filter]');
  const profilePanel = $('#tabpanel');
  const profileGrid = $('#profile-post-grid');
  const profileEmpty = $('#profile-empty');
  if (profileFilters.length && profilePanel && profileGrid && profileEmpty) {
    const profilePosts = $$('.post-tile[data-post-type]', profileGrid);
    const isOwnProfile = $('#profile-posts')?.dataset.isOwnProfile === 'true';
    const emptyTitle = $('#profile-empty-title');
    const emptyDescription = $('#profile-empty-description');
    const createLink = $('#profile-empty-create');
    const emptyTitles = {
      poem: 'Пока нет стихов',
      song: 'Пока нет песен',
      quote: 'Пока нет цитат',
      prose: 'Пока нет прозы',
    };

    function selectProfileFilter(filter) {
      const visiblePosts = profilePosts.filter(
        (post) => filter === 'all' || post.dataset.postType === filter,
      );

      profileFilters.forEach((button) => {
        const selected = button.dataset.profileFilter === filter;
        button.setAttribute('aria-selected', String(selected));
        button.tabIndex = selected ? 0 : -1;
      });
      profilePosts.forEach((post) => {
        post.hidden = filter !== 'all' && post.dataset.postType !== filter;
      });
      profilePanel.setAttribute('aria-labelledby', `profile-filter-${filter}`);
      profileGrid.hidden = visiblePosts.length === 0;
      profileEmpty.hidden = visiblePosts.length !== 0;

      if (visiblePosts.length === 0 && emptyTitle && emptyDescription) {
        if (profilePosts.length === 0 && isOwnProfile) {
          emptyTitle.textContent = 'Здесь появятся ваши стихи';
          emptyDescription.textContent =
            'Создайте свою первую карточку со стихами, песней, цитатой или прозой.';
        } else if (filter === 'all') {
          emptyTitle.textContent = 'Пока нет публикаций';
          emptyDescription.textContent = 'Автор ещё не добавил публикации.';
        } else {
          emptyTitle.textContent = emptyTitles[filter];
          emptyDescription.textContent = isOwnProfile
            ? 'Попробуйте создать новую публикацию в этом формате.'
            : 'Автор ещё не добавил записи в этом формате.';
        }
      }

      if (createLink) {
        createLink.hidden = !isOwnProfile;
      }
    }

    profileFilters.forEach((button) => {
      button.addEventListener('click', () => {
        selectProfileFilter(button.dataset.profileFilter);
      });
    });
    selectProfileFilter('all');
  }

  const passwordToggle = $('#pw-toggle');
  const passwordForm = $('#form-password');
  if (passwordToggle && passwordForm) {
    passwordToggle.addEventListener('click', () => {
      const open = passwordForm.hidden;
      passwordForm.hidden = !open;
      passwordToggle.setAttribute('aria-expanded', String(open));
    });
  }

  const modal = $('#delete-modal');
  const openDelete = $('#delete-open');
  const cancelDelete = $('#delete-cancel');
  function closeDeleteModal() {
    if (!modal) return;
    modal.hidden = true;
    openDelete?.focus();
  }
  if (modal && openDelete) {
    openDelete.addEventListener('click', () => {
      modal.hidden = false;
      $('input', modal)?.focus();
    });
    cancelDelete?.addEventListener('click', closeDeleteModal);
    modal.addEventListener('click', (event) => {
      if (event.target === modal) closeDeleteModal();
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && !modal.hidden) closeDeleteModal();
    });
  }
})();
