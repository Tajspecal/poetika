import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

<<<<<<< HEAD
from accounts.models import Follow, Profile
from .models import Conversation, Note
=======
from accounts.models import Follow

from .models import Note
>>>>>>> cad0c3067fdd322eda36d336325bf81124f43a50


class NoteFeedTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.viewer = user_model.objects.create_user(username="viewer", password="password")
        self.followed = user_model.objects.create_user(username="followed", password="password")
        self.not_followed = user_model.objects.create_user(username="not-followed", password="password")
        Follow.objects.create(follower=self.viewer, following=self.followed)
<<<<<<< HEAD
        Profile.objects.create(user=self.followed, avatar="avatars/followed.png")
=======
>>>>>>> cad0c3067fdd322eda36d336325bf81124f43a50

        expires_at = timezone.now() + timedelta(hours=1)
        self.active_note = Note.objects.create(author=self.followed, text="Следимая заметка", expires_at=expires_at)
        Note.objects.create(
            author=self.followed,
            text="Просроченная заметка",
            expires_at=timezone.now() - timedelta(hours=1),
        )
        Note.objects.create(author=self.not_followed, text="Чужая заметка", expires_at=expires_at)
        self.client.force_login(self.viewer)

    def test_chats_contains_notes_only_from_followed_users(self):
        response = self.client.get(reverse("chat:chats"))

        self.assertEqual(response.status_code, 200)
        notes = json.loads(response.context["db_notes_json"])
        self.assertEqual([note["author"]["username"] for note in notes], ["followed"])
        self.assertEqual(notes[0]["expiresAt"], self.active_note.expires_at.isoformat())
<<<<<<< HEAD
        self.assertEqual(notes[0]["author"]["avatarUrl"], "/media/avatars/followed.png")
=======
>>>>>>> cad0c3067fdd322eda36d336325bf81124f43a50

    def test_note_list_contains_notes_only_from_followed_users(self):
        response = self.client.get(reverse("chat:note-list"))

        self.assertEqual(response.status_code, 200)
        notes = response.json()["notes"]
        self.assertEqual([note["authorId"] for note in notes], [self.followed.pk])
        self.assertEqual(notes[0]["expiresAt"], self.active_note.expires_at.isoformat())
<<<<<<< HEAD
        self.assertEqual(notes[0]["avatarUrl"], "/media/avatars/followed.png")

    def test_dialog_data_includes_profile_avatar_url(self):
        conversation = Conversation.objects.create()
        conversation.participants.add(self.viewer, self.followed)

        response = self.client.get(reverse("chat:chats"))

        self.assertEqual(response.status_code, 200)
        dialogs = json.loads(response.context["db_dialogs_json"])
        self.assertEqual(dialogs[0]["author"]["avatarUrl"], "/media/avatars/followed.png")

    def test_my_note_data_includes_profile_avatar_url(self):
        Profile.objects.create(user=self.viewer, avatar="avatars/viewer.png")

        response = self.client.get(reverse("chat:chats"))

        self.assertEqual(response.status_code, 200)
        my_note = json.loads(response.context["db_my_note_json"])
        self.assertEqual(my_note["avatarUrl"], "/media/avatars/viewer.png")
=======
>>>>>>> cad0c3067fdd322eda36d336325bf81124f43a50
