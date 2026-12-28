from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import Follow, Profile

User = get_user_model()


class AccountFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="reader",
            email="reader@example.com",
            password="S0mething-Long-And-Unique!",
        )

    def test_service_worker_caches_offline_pages_and_local_assets(self):
        response = self.client.get(reverse("service-worker"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "misra-cache-v5-")
        self.assertContains(response, "'/posts/feed/'")
        self.assertContains(response, "'/static/accounts/accounts.css'")
        self.assertContains(response, "MAX_CACHE_BYTES = 16 * 1024 * 1024")
        self.assertContains(response, "MAX_PAGE_ENTRIES = 12")
        self.assertContains(response, "async function cacheFirst(request)")
        self.assertContains(response, "const USER_ID =")
        self.assertNotContains(response, "ignoreSearch: true")
        self.assertNotContains(response, "cacheFirstAvatar")
        self.assertNotContains(response, "fonts.googleapis.com")

    def test_pwa_manifest_and_offline_status_are_available(self):
        service_worker = self.client.get(reverse("service-worker"))
        head = self.client.get(reverse("accounts:login"))

        self.assertEqual(service_worker.status_code, 200)
        self.assertContains(service_worker, "OFFLINE_URL")
        self.assertContains(service_worker, "misra-cache-v5-")
        self.assertContains(head, 'rel="manifest"')
        self.assertContains(head, "offline-queue.js")
        self.assertContains(head, 'id="offline-status"')
        self.assertContains(head, "sw.js?user=")

    def test_settings_page_has_clear_cache_button(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("accounts:settings"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="clear-cache"')
        self.assertContains(response, "Очистить кэш")

    def test_login_accepts_username_or_email(self):
        for identifier in ("reader", "READER@example.com"):
            with self.subTest(identifier=identifier):
                response = self.client.post(
                    reverse("accounts:login"),
                    {
                        "username": identifier,
                        "password": "S0mething-Long-And-Unique!",
                    },
                )
                self.assertRedirects(response, reverse("accounts:my-profile"))
                self.assertTrue(
                    self.client.session.get_expire_at_browser_close()
                )
                self.client.logout()

    def test_remember_checkbox_keeps_default_session_expiry(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "reader",
                "password": "S0mething-Long-And-Unique!",
                "remember": "on",
            },
        )

        self.assertRedirects(response, reverse("accounts:my-profile"))
        self.assertFalse(
            self.client.session.get_expire_at_browser_close()
        )

    def test_login_rejects_ambiguous_email(self):
        User.objects.create_user(
            username="another_reader",
            email="reader@example.com",
            password="A-Different-Strong-Password!2026",
        )
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "reader@example.com",
                "password": "S0mething-Long-And-Unique!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].non_field_errors())

    def test_registration_creates_profile_and_signs_user_in(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "name": "Новый автор",
                "username": "new_author",
                "email": "author@example.com",
                "password1": "A-Different-Strong-Password!2026",
                "password2": "A-Different-Strong-Password!2026",
            },
        )

        self.assertRedirects(response, reverse("accounts:my-profile"))
        user = User.objects.get(username="new_author")
        self.assertEqual(user.first_name, "Новый автор")
        self.assertTrue(Profile.objects.filter(user=user).exists())
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_registration_accepts_numeric_password_1234(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "name": "Короткий пароль",
                "username": "short_pass",
                "email": "short@example.com",
                "password1": "1234",
                "password2": "1234",
            },
        )

        self.assertRedirects(response, reverse("accounts:my-profile"))
        user = User.objects.get(username="short_pass")
        self.assertTrue(user.check_password("1234"))

    def test_profile_edit_accepts_bio_and_avatar(self):
        image_bytes = BytesIO()
        Image.new("RGB", (4, 4), color="gold").save(image_bytes, format="PNG")
        upload = SimpleUploadedFile(
            "avatar.png",
            image_bytes.getvalue(),
            content_type="image/png",
        )
        self.client.force_login(self.user)

        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    reverse("accounts:edit-profile"),
                    {
                        "name": "Читатель",
                        "bio": "Слова и тишина",
                        "avatar": upload,
                        "avatar_color": "3",
                    },
                )

        self.assertRedirects(response, reverse("accounts:my-profile"))
        profile = Profile.objects.get(user=self.user)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Читатель")
        self.assertEqual(profile.bio, "Слова и тишина")
        self.assertEqual(profile.avatar_color, 3)
        self.assertTrue(profile.avatar.name.startswith("avatars/"))

    def test_profile_avatar_is_compressed_and_resized(self):
        image_bytes = BytesIO()
        Image.new("RGB", (1600, 900), color="navy").save(
            image_bytes,
            format="PNG",
        )
        upload = SimpleUploadedFile(
            "large-avatar.png",
            image_bytes.getvalue(),
            content_type="image/png",
        )
        self.client.force_login(self.user)

        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    reverse("accounts:edit-profile"),
                    {
                        "name": "Читатель",
                        "bio": "",
                        "avatar": upload,
                        "avatar_color": "1",
                    },
                )
                profile = Profile.objects.get(user=self.user)
                with profile.avatar.open("rb") as avatar_file:
                    with Image.open(avatar_file) as stored:
                        stored_format = stored.format
                        stored_size = stored.size

        self.assertRedirects(response, reverse("accounts:my-profile"))
        self.assertEqual(stored_format, "JPEG")
        self.assertEqual(stored_size, (144, 144))

    def test_profile_edit_replaces_avatar_url(self):
        self.client.force_login(self.user)

        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                first_bytes = BytesIO()
                Image.new("RGB", (4, 4), color="gold").save(
                    first_bytes,
                    format="PNG",
                )
                first_upload = SimpleUploadedFile(
                    "avatar.png",
                    first_bytes.getvalue(),
                    content_type="image/png",
                )
                self.client.post(
                    reverse("accounts:edit-profile"),
                    {
                        "name": "Читатель",
                        "bio": "",
                        "avatar": first_upload,
                        "avatar_color": "1",
                    },
                )
                first_name = Profile.objects.get(user=self.user).avatar.name

                second_bytes = BytesIO()
                Image.new("RGB", (4, 4), color="blue").save(
                    second_bytes,
                    format="PNG",
                )
                second_upload = SimpleUploadedFile(
                    "avatar.png",
                    second_bytes.getvalue(),
                    content_type="image/png",
                )
                self.client.post(
                    reverse("accounts:edit-profile"),
                    {
                        "name": "Читатель",
                        "bio": "",
                        "avatar": second_upload,
                        "avatar_color": "1",
                    },
                )
                profile = Profile.objects.get(user=self.user)
                second_name = profile.avatar.name

                self.assertNotEqual(first_name, second_name)

    def test_profile_edit_can_remove_current_avatar(self):
        image_bytes = BytesIO()
        Image.new("RGB", (4, 4), color="gold").save(image_bytes, format="PNG")
        upload = SimpleUploadedFile(
            "avatar.png",
            image_bytes.getvalue(),
            content_type="image/png",
        )
        self.client.force_login(self.user)

        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                profile = Profile.objects.create(user=self.user)
                profile.avatar.save("avatar.png", upload, save=True)
                edit_url = reverse("accounts:edit-profile")
                page = self.client.get(edit_url)
                self.assertContains(page, 'aria-label="Изменить фото профиля"')
                self.assertContains(page, 'id="avatar-remove-trigger"')
                self.assertNotContains(page, 'class="avatar-remove"')
                self.assertNotContains(page, "На данный момент")

                response = self.client.post(
                    edit_url,
                    {
                        "name": "Читатель",
                        "bio": "",
                        "avatar_color": "1",
                        "avatar-clear": "on",
                    },
                )
                profile.refresh_from_db()

        self.assertRedirects(response, reverse("accounts:my-profile"))
        self.assertFalse(profile.avatar)

    def test_follow_and_unfollow_another_profile(self):
        other = User.objects.create_user(
            username="poet",
            email="poet@example.com",
            password="A-Different-Strong-Password!2026",
        )
        self.client.force_login(self.user)
        url = reverse("accounts:toggle-follow", args=(other.username,))

        self.client.post(url)
        self.assertTrue(
            Follow.objects.filter(follower=self.user, following=other).exists()
        )
        self.client.post(url)
        self.assertFalse(
            Follow.objects.filter(follower=self.user, following=other).exists()
        )

    def test_user_cannot_follow_themselves(self):
        self.client.force_login(self.user)
        self.client.post(
            reverse("accounts:toggle-follow", args=(self.user.username,))
        )

        self.assertFalse(Follow.objects.exists())

    def test_public_profile_and_connections_pages_render(self):
        profile_response = self.client.get(
            reverse("accounts:public-profile", args=(self.user.username,))
        )
        connections_response = self.client.get(
            reverse(
                "accounts:connections",
                args=(self.user.username, "followers"),
            )
        )

        self.assertContains(profile_response, "@reader")
        self.assertNotContains(profile_response, 'aria-label="Настройки"')
        self.assertContains(connections_response, "Подписчики")

    def test_connections_page_renders_uploaded_avatar(self):
        follower = User.objects.create_user(username="follower", password="password")
        Profile.objects.create(user=follower, avatar="avatars/follower.png")
        Follow.objects.create(follower=follower, following=self.user)

        response = self.client.get(
            reverse("accounts:connections", args=(self.user.username, "followers"))
        )

        self.assertContains(response, 'src="/media/avatars/follower.png"')

    def test_own_profile_has_settings_button(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("accounts:my-profile"))

        self.assertContains(response, 'aria-label="Настройки"')
        self.assertContains(response, reverse("accounts:settings"))

    def test_logout_from_settings_ends_session(self):
        self.client.force_login(self.user)

        settings_response = self.client.get(reverse("accounts:settings"))
        self.assertContains(settings_response, "Безопасность")
        self.assertContains(settings_response, "Выйти")
        self.assertNotContains(settings_response, "Редактировать профиль")
        self.assertContains(
            settings_response,
            f'action="{reverse("accounts:logout")}"',
        )
        self.assertNotContains(settings_response, 'id="form-edit"')

        response = self.client.post(reverse("accounts:logout"))

        self.assertRedirects(response, reverse("accounts:login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_password_change_keeps_user_authenticated(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("accounts:change-password"),
            {
                "old_password": "S0mething-Long-And-Unique!",
                "new_password1": "1234",
                "new_password2": "1234",
            },
        )

        self.assertRedirects(response, reverse("accounts:edit-profile"))
        self.assertTrue(self.client.session.get("_auth_user_id"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("1234"))

    def test_delete_account_requires_correct_password(self):
        self.client.force_login(self.user)
        delete_url = reverse("accounts:delete-account")

        response = self.client.post(delete_url, {"password": "wrong"})
        self.assertEqual(response.status_code, 400)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

        response = self.client.post(
            delete_url,
            {"password": "S0mething-Long-And-Unique!"},
        )
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())

    def test_authenticated_navigation_sections_render(self):
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("accounts:section", args=("feed",))
        )

        self.assertContains(response, "Лента")
        self.assertContains(response, "Раздел появится на следующем шаге")

    def test_edit_profile_page_renders_avatar_controls_without_security_controls(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:edit-profile"))

        self.assertContains(response, "Цвет аватара")
        self.assertContains(response, 'aria-label="Изменить фото профиля"')
        self.assertContains(response, 'id="avatar-crop-modal"')
        self.assertContains(response, "Кадрировать фото")
        self.assertNotContains(response, 'class="avatar-upload__button"')
        self.assertNotContains(response, "На данный момент")
        self.assertContains(
            response,
            f'class="text-btn text-btn--muted" href="{reverse("accounts:my-profile")}">Назад</a>',
        )
        self.assertNotContains(response, "Сменить пароль")
        self.assertNotContains(response, "Удалить аккаунт")

    def test_settings_page_renders_security_controls(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:settings"))

        self.assertContains(response, "Безопасность")
        self.assertContains(response, "Сменить пароль")
        self.assertContains(response, "Удалить аккаунт")

    def test_language_can_be_changed_in_settings(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("accounts:set-language"),
            {"language": "en"},
        )

        self.assertRedirects(response, reverse("accounts:settings"))
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.language, "en")
        self.assertEqual(self.client.session["interface_language"], "en")
        for page_name in ("posts:feed", "posts:search", "chat:chats"):
            with self.subTest(page=page_name):
                page = self.client.get(reverse(page_name))
                self.assertContains(page, '<html lang="en" dir="ltr"')
                self.assertContains(page, "accounts/i18n.js")
