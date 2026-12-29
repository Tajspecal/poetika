from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from . import supabase
from posts.forms import PostForm
from posts.models import Post


class SupabaseRepositoryTests(SimpleTestCase):
    def test_rejects_tables_outside_the_application_schema(self):
        with self.assertRaises(ValueError):
            supabase.read_many("django_session", limit=1)

    def test_update_requires_a_filter(self):
        with self.assertRaises(ValueError):
            supabase.update_records("posts_post", {"title": "Changed"}, filters=())

    def test_delete_requires_a_filter(self):
        with self.assertRaises(ValueError):
            supabase.delete_records("posts_post", filters=())

    def test_in_filter_rejects_an_empty_sequence(self):
        query = Mock()
        with self.assertRaises(ValueError):
            supabase._apply_filters(query, (("id", "in_", ()),))
        query.in_.assert_not_called()

    def test_chat_message_insert_supplies_model_defaults(self):
        values = supabase._write_values(
            "chat_message",
            {"conversation_id": 1, "author_id": 2},
            creating=True,
        )

        self.assertEqual(values["text"], "")
        self.assertEqual(values["reactions"], {})
        self.assertFalse(values["is_edited"])
        self.assertFalse(values["is_pinned"])
        self.assertFalse(values["deleted_for_all"])
        self.assertFalse(values["is_read"])
        self.assertIn("created_at", values)
        self.assertIn("updated_at", values)

    def test_note_insert_supplies_expiration(self):
        values = supabase._write_values(
            "chat_note",
            {"author_id": 1, "text": "note"},
            creating=True,
        )

        self.assertIsNone(values["post_id"])
        self.assertIn("expires_at", values)

    def test_post_upsert_requires_original_creation_timestamp(self):
        with self.assertRaises(ValueError):
            supabase.upsert_record(
                "posts_post",
                {"id": 1, "title": "Changed"},
                conflict_columns=("id",),
            )

    @override_settings(SUPABASE_REST_MODE=True)
    @patch("posts.forms.post_model_from_row")
    @patch("posts.forms.create_post")
    def test_post_form_inserts_author_id_without_assigning_non_model_user(
        self,
        create_post,
        post_model_from_row,
    ):
        create_post.return_value = {"id": 7}
        post_model_from_row.side_effect = lambda row, author: Post(
            id=row["id"],
            author_id=author.pk,
        )
        form = PostForm(
            {
                "post_type": "poem",
                "title": "",
                "author_display": "",
                "text": "Test post",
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
                "frame_color": "#1C1F24",
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
        post = form.save(commit=False)
        post.author_id = 42
        post._state.fields_cache["author"] = type(
            "UserStub",
            (),
            {"pk": 42},
        )()

        form.save()

        self.assertEqual(create_post.call_args.args[0]["author_id"], 42)

    @patch("config.supabase.get_supabase_admin_client")
    def test_count_uses_a_head_request(self, get_client):
        query = get_client.return_value.table.return_value.select.return_value
        query.execute.return_value = SimpleNamespace(count=7)

        self.assertEqual(supabase.count_rows("posts_post"), 7)
        get_client.return_value.table.return_value.select.assert_called_once_with(
            "id",
            count="exact",
            head=True,
        )

    @patch("config.supabase.read_many")
    def test_read_all_fetches_subsequent_pages(self, read_many):
        read_many.side_effect = [
            [{"id": 1}, {"id": 2}],
            [{"id": 3}],
        ]

        rows = supabase.read_all("posts_post", page_size=2)

        self.assertEqual([row["id"] for row in rows], [1, 2, 3])
        self.assertEqual(read_many.call_args_list[1].kwargs["offset"], 2)

    @patch("config.supabase.read_many")
    def test_read_one_rejects_multiple_matches(self, read_many):
        read_many.return_value = [{"id": 1}, {"id": 2}]

        with self.assertRaises(ImproperlyConfigured):
            supabase.read_one("auth_user", filters=(("username", "eq", "poet"),))
