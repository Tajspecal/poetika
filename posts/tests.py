from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Post

User = get_user_model()


class PostProfileFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="poet",
            password="test-password",
        )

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

    def test_post_detail_shows_full_publication_and_author(self):
        post = Post.objects.create(
            author=self.user,
            title="Ночной трамвай",
            text="Первая строка.\nВторая строка.",
        )

        response = self.client.get(reverse("posts:detail", args=(post.pk,)))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ночной трамвай")
        self.assertContains(response, "Первая строка.")
        self.assertContains(response, "Вторая строка.")
        self.assertContains(response, "@poet")
        self.assertContains(response, reverse("accounts:public-profile", args=("poet",)))
        self.assertNotContains(response, reverse("posts:edit", args=(post.pk,)))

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
                "font_size": "21",
            },
        )

        self.assertRedirects(response, reverse("posts:detail", args=(post.pk,)))
        post.refresh_from_db()
        self.assertEqual(post.title, "Обновлённый текст")
        self.assertEqual(post.text, "Новая версия")
        self.assertEqual(post.theme, "sakura")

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
