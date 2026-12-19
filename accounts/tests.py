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
                self.client.logout()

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
                "username": "new_author",
                "email": "author@example.com",
                "password1": "A-Different-Strong-Password!2026",
                "password2": "A-Different-Strong-Password!2026",
            },
        )

        self.assertRedirects(response, reverse("accounts:my-profile"))
        user = User.objects.get(username="new_author")
        self.assertTrue(Profile.objects.filter(user=user).exists())
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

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
                    {"bio": "Слова и тишина", "avatar": upload},
                )

        self.assertRedirects(response, reverse("accounts:my-profile"))
        profile = Profile.objects.get(user=self.user)
        self.assertEqual(profile.bio, "Слова и тишина")
        self.assertTrue(profile.avatar.name.startswith("avatars/"))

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
        self.assertContains(connections_response, "Подписчики")
