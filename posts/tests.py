import json
from datetime import timedelta
from io import BytesIO
from urllib.error import HTTPError
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profile
from chat.models import Conversation, Message
from interactions.models import PostReport, PostShare

from chat.models import Conversation, Message
from interactions.models import PostReport, PostShare

from .models import Post
from .transliteration import GeminiTransliterationError, transliterate_text

User = get_user_model()


class PostProfileFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="poet",
            password="test-password",
        )

    def test_feed_and_search_author_data_include_profile_avatar_url(self):
        Profile.objects.create(user=self.user, avatar="avatars/poet.png")
        no_photo_user = User.objects.create_user(username="no-photo", password="test-password")
        self.client.force_login(self.user)

        for route_name in ("posts:feed", "posts:search"):
            with self.subTest(route_name=route_name):
                response = self.client.get(reverse(route_name))

                self.assertEqual(response.status_code, 200)
                authors = json.loads(response.context["db_authors_json"])
                poet = next(author for author in authors if author["username"] == "poet")
                no_photo = next(author for author in authors if author["username"] == "no-photo")
                self.assertEqual(poet["avatarUrl"], "/media/avatars/poet.png")
                self.assertEqual(no_photo["avatarUrl"], "")

    @override_settings(GEMINI_API_KEY="")
    def test_transliteration_endpoint_reports_missing_api_configuration(self):
        post = Post.objects.create(author=self.user, text="Шаҳри сабз")
        self.client.force_login(self.user)

        response = self.client.post(reverse("posts:transliterate", args=(post.pk,)))

        self.assertEqual(response.status_code, 503)
        self.assertIn("GEMINI_API_KEY", response.json()["error"])

    @patch("posts.transliteration.urlopen")
    def test_gemini_invalid_key_returns_actionable_error(self, urlopen):
        body = json.dumps({
            "error": {
                "code": 400,
                "message": "API key not valid.",
                "status": "INVALID_ARGUMENT",
                "details": [{"reason": "API_KEY_INVALID"}],
            }
        }).encode("utf-8")
        urlopen.side_effect = HTTPError(
            "https://generativelanguage.googleapis.com/",
            400,
            "Bad Request",
            {},
            BytesIO(body),
        )

        with self.assertRaises(GeminiTransliterationError) as raised:
            transliterate_text("Шаҳри сабз", api_key="invalid-key", model="test-model")

        self.assertIn("API_KEY_INVALID", str(raised.exception))
        self.assertIn("GEMINI_API_KEY", str(raised.exception))

    def test_post_detail_renders_inline_transliteration_controls(self):
        post = Post.objects.create(author=self.user, text="Шаҳри сабз")
        self.client.force_login(self.user)

        response = self.client.get(reverse("posts:detail", args=(post.pk,)))

        self.assertContains(response, "data-transliteration-original")
        self.assertContains(response, "data-transliteration-panel")
        self.assertContains(response, "data-transliteration-label")
        self.assertContains(response, 'data-transliteration-tab="fa"')

    @override_settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="test-model")
    @patch("posts.views.transliterate_text")
    def test_transliteration_endpoint_returns_transliterated_text(self, transliterate):
        post = Post.objects.create(author=self.user, text="Шаҳри сабз")
        self.client.force_login(self.user)
        transliterate.return_value = {
            "source": "tg",
            "tg": "Шаҳри сабз",
            "lat": "Šahri sabz",
            "fa": "شهری سبز",
            "unsure": [],
        }

        response = self.client.post(reverse("posts:transliterate", args=(post.pk,)))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["lat"], "Šahri sabz")
        self.assertFalse(response.json()["cached"])
        transliterate.assert_called_once_with(
            post.text,
            api_key="test-key",
            model="test-model",
        )

        other_user = User.objects.create_user(username="reader", password="test-password")
        self.client.force_login(other_user)
        with override_settings(GEMINI_API_KEY=""):
            cached_response = self.client.post(reverse("posts:transliterate", args=(post.pk,)))

        self.assertEqual(cached_response.status_code, 200)
        self.assertTrue(cached_response.json()["cached"])
        self.assertEqual(cached_response.json()["data"]["lat"], "Šahri sabz")
        transliterate.assert_called_once()

        post.text = "Матни дигар"
        post.save(update_fields=["text"])
        with override_settings(GEMINI_API_KEY="test-key"):
            updated_response = self.client.post(reverse("posts:transliterate", args=(post.pk,)))
        self.assertEqual(updated_response.status_code, 200)
        self.assertFalse(updated_response.json()["cached"])
        self.assertEqual(transliterate.call_count, 2)

    def test_sharing_post_creates_message_and_renders_it_in_chat(self):
        recipient = User.objects.create_user(username="reader", password="test-password")
        post = Post.objects.create(
            author=recipient,
            title="Тестовая осень",
            text="Листья падают на тихую дорогу.",
            theme="sakura",
            font="lora",
        )
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("posts:record-share", args=(post.pk,)),
            data=json.dumps({"recipient_id": recipient.pk, "text": "Посмотри эту публикацию"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["shares_count"], 1)
        self.assertEqual(PostShare.objects.filter(post=post, user=self.user).count(), 1)
        conversation = Conversation.objects.get(participants=self.user, messages__shared_post=post)
        message = Message.objects.get(conversation=conversation, shared_post=post)
        self.assertEqual(message.author, self.user)
        self.assertEqual(message.text, "Посмотри эту публикацию")
        self.assertEqual(set(conversation.participants.values_list("pk", flat=True)), {self.user.pk, recipient.pk})

        chats_response = self.client.get(reverse("chat:chats"))
        dialogs = json.loads(chats_response.context["db_dialogs_json"])
        serialized_message_id = f"m{message.pk}"
        shared_message = next(
            item
            for dialog in dialogs
            for item in dialog["messages"]
            if item["id"] == serialized_message_id
        )
        self.assertEqual(shared_message["sharedPost"]["title"], "Тестовая осень")
        self.assertEqual(shared_message["sharedPost"]["font"], "lora")

    def test_user_can_report_a_post_only_once(self):
        author = User.objects.create_user(username="author", password="test-password")
        post = Post.objects.create(author=author, text="Публикация")
        self.client.force_login(self.user)
        url = reverse("posts:report", args=(post.pk,))

        first_response = self.client.post(url, {"reason": PostReport.Reason.SPAM})
        second_response = self.client.post(url, {"reason": PostReport.Reason.OTHER})

        self.assertEqual(first_response.status_code, 200)
        self.assertTrue(first_response.json()["created"])
        self.assertEqual(second_response.status_code, 200)
        self.assertFalse(second_response.json()["created"])
        self.assertEqual(PostReport.objects.filter(post=post, reporter=self.user).count(), 1)

    def test_user_cannot_report_own_post_or_submit_invalid_reason(self):
        post = Post.objects.create(author=self.user, text="Моя публикация")
        self.client.force_login(self.user)

        own_post_response = self.client.post(
            reverse("posts:report", args=(post.pk,)),
            {"reason": PostReport.Reason.SPAM},
        )
        other_author = User.objects.create_user(username="author", password="test-password")
        other_post = Post.objects.create(author=other_author, text="Чужая публикация")
        invalid_reason_response = self.client.post(
            reverse("posts:report", args=(other_post.pk,)),
            {"reason": "invalid"},
        )
        oversized_details_response = self.client.post(
            reverse("posts:report", args=(other_post.pk,)),
            {"reason": PostReport.Reason.OTHER, "details": "x" * 501},
        )

        self.assertEqual(own_post_response.status_code, 400)
        self.assertEqual(invalid_reason_response.status_code, 400)
        self.assertEqual(oversized_details_response.status_code, 400)
        self.assertFalse(PostReport.objects.exists())

    def test_feed_cards_include_the_report_menu(self):
        author = User.objects.create_user(username="author", password="test-password")
        Post.objects.create(author=author, text="Публикация")
        self.client.force_login(self.user)

        response = self.client.get(reverse("posts:feed"))

        self.assertContains(response, "data-post-menu")
        self.assertContains(response, "data-report-post")
        self.assertContains(response, "Пожаловаться")

    def test_feed_includes_skeletons_and_tajik_empty_state_copy(self):
        self.client.force_login(self.user)
        session = self.client.session
        session["interface_language"] = "tg"
        session.save()

        response = self.client.get(reverse("posts:feed"))

        self.assertContains(response, 'lang="tg"')
        self.assertContains(response, 'id="feedList" aria-busy="true"')
        self.assertContains(response, 'class="skeleton skeleton-avatar"')
        self.assertContains(response, "accounts/skeleton.js")
        self.assertContains(response, "Кӯшиш кунед, ки филтри формат ё барчаспро тоза кунед.")
        self.assertContains(response, "Ҳамаро нишон додан")

    def test_feed_and_feed_api_return_newest_posts_first(self):
        older_post = Post.objects.create(author=self.user, text="Старая публикация")
        newer_post = Post.objects.create(author=self.user, text="Новая публикация")
        tied_post = Post.objects.create(author=self.user, text="Публикация с тем же временем")
        now = timezone.now()
        Post.objects.filter(pk=older_post.pk).update(created_at=now - timedelta(minutes=1))
        Post.objects.filter(pk__in=(newer_post.pk, tied_post.pk)).update(created_at=now)
        self.client.force_login(self.user)

        feed_response = self.client.get(reverse("posts:feed"))
        api_response = self.client.get(reverse("posts:feed-api"))
        expected_ids = [
            f"db-{tied_post.pk}",
            f"db-{newer_post.pk}",
            f"db-{older_post.pk}",
        ]

        self.assertEqual(
            [post["id"] for post in json.loads(feed_response.context["db_posts_json"])],
            expected_ids,
        )
        self.assertEqual(
            [post["id"] for post in api_response.json()["posts"]],
            expected_ids,
        )

    def test_search_loads_six_items_then_returns_next_page(self):
        for index in range(7):
            author = User.objects.create_user(
                username=f"search-author-{index}",
                password="test-password",
            )
            Post.objects.create(author=author, text=f"Публикация {index}")
        self.client.force_login(self.user)

        first_page = self.client.get(reverse("posts:search"))
        next_page = self.client.get(reverse("posts:search-page"), {"page": 2})

        self.assertEqual(len(json.loads(first_page.context["db_authors_json"])), 6)
        self.assertEqual(len(json.loads(first_page.context["db_posts_json"])), 6)
        self.assertTrue(first_page.context["search_has_next"])
        self.assertEqual(len(next_page.json()["authors"]), 2)
        self.assertEqual(len(next_page.json()["posts"]), 1)
        self.assertFalse(next_page.json()["has_next"])
        self.assertIsNone(next_page.json()["next_page"])

    def test_search_pagination_continues_after_author_pages_end(self):
        for index in range(13):
            Post.objects.create(author=self.user, text=f"Публикация {index}")
        self.client.force_login(self.user)

        second_page = self.client.get(reverse("posts:search-page"), {"page": 2}).json()
        third_page = self.client.get(reverse("posts:search-page"), {"page": 3}).json()

        self.assertEqual(second_page["authors"], [])
        self.assertEqual(len(second_page["posts"]), 6)
        self.assertTrue(second_page["has_next"])
        self.assertEqual(second_page["next_page"], 3)
        self.assertEqual(third_page["authors"], [])
        self.assertEqual(len(third_page["posts"]), 1)
        self.assertFalse(third_page["has_next"])

    def test_profile_renders_format_filters_and_post_detail_link(self):
        post = Post.objects.create(
            author=self.user,
            title="Ночной трамвай",
            text="Трамвай едет сквозь ночной город.",
            post_type=Post.PostType.POEM,
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("accounts:my-profile"))

        self.assertContains(response, 'data-profile-filter="all"')
        self.assertContains(response, 'data-profile-filter="song"')
        self.assertContains(response, 'data-post-type="poem"')
        self.assertContains(response, reverse("posts:detail", args=(post.pk,)))

    def test_profile_posts_are_ordered_newest_first(self):
        older_post = Post.objects.create(author=self.user, text="Старая публикация")
        newer_post = Post.objects.create(author=self.user, text="Новая публикация")
        tied_post = Post.objects.create(author=self.user, text="Публикация с тем же временем")
        now = timezone.now()
        Post.objects.filter(pk=older_post.pk).update(created_at=now - timedelta(minutes=1))
        Post.objects.filter(pk__in=(newer_post.pk, tied_post.pk)).update(created_at=now)
        self.client.force_login(self.user)

        response = self.client.get(reverse("accounts:my-profile"))

        self.assertEqual(
            [post.pk for post in response.context["posts"]],
            [tied_post.pk, newer_post.pk, older_post.pk],
        )

    def test_post_detail_shows_full_publication_and_author(self):
        post = Post.objects.create(
            author=self.user,
            title="Ночной трамвай",
            text="Первая строка.\nВторая строка.",
        )
        self.assertEqual(post.title_align, "center")
        self.assertEqual(post.author_align, "right")

        response = self.client.get(reverse("posts:detail", args=(post.pk,)))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ночной трамвай")
        self.assertContains(response, "Первая строка.")
        self.assertContains(response, "Вторая строка.")
        self.assertContains(response, "text-align:center;font-size:23px")
        self.assertContains(response, "@poet")
        self.assertContains(response, reverse("accounts:public-profile", args=("poet",)))
        self.assertNotContains(response, reverse("posts:edit", args=(post.pk,)))

    def test_authenticated_post_detail_lists_real_share_recipients(self):
        recipient = User.objects.create_user(username="reader", password="test-password")
        post = Post.objects.create(author=self.user, title="Моя публикация", text="Текст")
        self.client.force_login(self.user)

        response = self.client.get(reverse("posts:detail", args=(post.pk,)))

        self.assertContains(response, 'id="detailShareDialog"')
        self.assertContains(response, f'data-share-recipient="{recipient.pk}"')
        self.assertContains(response, "@reader")

    def test_owner_detail_has_edit_and_delete_actions(self):
        post = Post.objects.create(
            author=self.user,
            title="Моя публикация",
            text="Текст",
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("posts:detail", args=(post.pk,)))

        self.assertContains(response, reverse("posts:edit", args=(post.pk,)))
        self.assertContains(response, f'action="{reverse("posts:delete", args=(post.pk,))}"')

    def test_owner_can_edit_a_publication(self):
        post = Post.objects.create(
            author=self.user,
            title="Черновик",
            text="Старый текст",
        )
        self.client.force_login(self.user)
        edit_page = self.client.get(reverse("posts:edit", args=(post.pk,)))
        self.assertContains(edit_page, "Редактирование")
        self.assertContains(edit_page, 'value="Черновик"')

        response = self.client.post(
            reverse("posts:edit", args=(post.pk,)),
            {
                "post_type": "poem",
                "title": "Обновлённый текст",
                "text": "Новая версия",
                "source": "",
                "tags": "новое",
                "theme": "sakura",
                "font": "lora",
                "align": "center",
                "title_align": "right",
                "author_align": "left",
                "font_size": "21",
                "title_font_size": "26",
                "author_font_size": "14",
                "author_display": "Анна",
                "custom_background": json.dumps(
                    {
                        "mode": "gradient",
                        "c1": "#FDF9F1",
                        "c2": "#E8D7B9",
                        "angle": 145,
                        "textColor": "#1C1F24",
                    }
                ),
                "frame": "gold",
                "frame_color": "#C8A252",
            },
        )

        self.assertRedirects(response, reverse("posts:detail", args=(post.pk,)))
        post.refresh_from_db()
        self.assertEqual(post.title, "Обновлённый текст")
        self.assertEqual(post.text, "Новая версия")
        self.assertEqual(post.theme, "sakura")
        self.assertEqual(post.author_display, "Анна")
        self.assertEqual(post.custom_background["mode"], "gradient")
        self.assertEqual(post.frame, "gold")
        self.assertEqual(post.frame_color, "#C8A252")
        self.assertEqual(post.title_align, "right")
        self.assertEqual(post.author_align, "left")
        self.assertEqual(post.title_font_size, 26)
        self.assertEqual(post.author_font_size, 14)
        detail = self.client.get(reverse("posts:detail", args=(post.pk,)))
        self.assertContains(detail, "text-align:left;font-size:14px")

    def test_create_saves_and_renders_author_and_editor_styles(self):
        self.client.force_login(self.user)
        editor = self.client.get(reverse("posts:create"))
        self.assertNotContains(editor, "data-align-target")
        self.assertNotContains(editor, "data-size-target")
        self.assertContains(editor, "posts/editor.js")
        self.assertContains(editor, 'name="author_align" value="right"')

        response = self.client.post(
            reverse("posts:create"),
            {
                "post_type": "poem",
                "title": "Свет",
                "author_display": "А. Автор",
                "text": "Строки о свете",
                "source": "",
                "tags": "",
                "theme": "plum",
                "font": "caveat",
                "align": "right",
                "author_align": "right",
                "title_align": "center",
                "font_size": "24",
                "title_font_size": "27",
                "author_font_size": "16",
                "custom_background": json.dumps(
                    {
                        "mode": "gradient",
                        "c1": "#FDF9F1",
                        "c2": "#E8D7B9",
                        "angle": 145,
                        "textColor": "#1C1F24",
                    }
                ),
                "frame": "double",
                "frame_color": "#C8A252",
            },
        )

        post = Post.objects.get(author=self.user)
        self.assertRedirects(response, reverse("accounts:my-profile"))
        self.assertEqual(post.author_display, "А. Автор")
        self.assertEqual(post.font, "caveat")
        self.assertEqual(post.align, "right")
        self.assertEqual(post.font_size, 24)
        self.assertEqual(post.title_align, "center")
        self.assertEqual(post.author_align, "right")
        self.assertEqual(post.title_font_size, 27)
        self.assertEqual(post.author_font_size, 16)

        detail = self.client.get(reverse("posts:detail", args=(post.pk,)))
        self.assertContains(detail, "А. Автор")
        self.assertContains(detail, "frame-double")
        self.assertContains(detail, "font-caveat")
        self.assertContains(detail, "background:linear-gradient")
        self.assertContains(detail, "text-align:center;font-size:27px")
        self.assertContains(detail, "text-align:right;font-size:16px")

        profile = self.client.get(reverse("accounts:my-profile"))
        self.assertContains(profile, "А. Автор")
        self.assertContains(profile, "frame-double")
        self.assertContains(profile, "font-caveat")

        for page_name in ("posts:feed", "posts:search"):
            page = self.client.get(reverse(page_name))
            self.assertEqual(page.status_code, 200)
            rendered_posts = json.loads(page.context["db_posts_json"])
            rendered_post = next(item for item in rendered_posts if item["id"] == f"db-{post.pk}")
            self.assertEqual(rendered_post["font"], post.font)

    def test_editor_rejects_invalid_colors(self):
        self.client.force_login(self.user)
        payload = {
            "post_type": "poem",
            "title": "",
            "author_display": "",
            "text": "Текст публикации",
            "source": "",
            "tags": "",
            "theme": "parchment",
            "font": "cormorant",
            "align": "left",
            "title_align": "center",
            "author_align": "right",
            "font_size": "19",
            "title_font_size": "23",
            "author_font_size": "14",
            "custom_background": "",
            "frame": "none",
            "frame_color": "red",
        }

        response = self.client.post(reverse("posts:create"), payload)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Post.objects.exists())
        self.assertIn("frame_color", response.context["form"].errors)

        payload["frame_color"] = "#1C1F24"
        payload["custom_background"] = json.dumps(
            {
                "mode": "solid",
                "c1": "red",
                "textColor": "#1C1F24",
            }
        )
        response = self.client.post(reverse("posts:create"), payload)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Post.objects.exists())
        self.assertIn("custom_background", response.context["form"].errors)

    def test_only_owner_can_delete_a_publication(self):
        post = Post.objects.create(
            author=self.user,
            title="Моя публикация",
            text="Текст",
        )
        other_user = User.objects.create_user(
            username="other",
            password="another-test-password",
        )
        self.client.force_login(other_user)

        response = self.client.post(reverse("posts:delete", args=(post.pk,)))

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Post.objects.filter(pk=post.pk).exists())

        self.client.force_login(self.user)
        response = self.client.post(reverse("posts:delete", args=(post.pk,)))
        self.assertRedirects(response, reverse("accounts:my-profile"))
        self.assertFalse(Post.objects.filter(pk=post.pk).exists())

    def test_unknown_post_detail_returns_404(self):
        response = self.client.get(reverse("posts:detail", args=(999,)))

        self.assertEqual(response.status_code, 404)
