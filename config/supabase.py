from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
from functools import lru_cache
import re
from typing import TYPE_CHECKING

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from postgrest import SyncQueryRequestBuilder, SyncSelectRequestBuilder
from supabase import Client, create_client

if TYPE_CHECKING:
    from accounts.models import Profile
    from accounts.supabase_auth import SupabaseUser
    from posts.models import Post


TABLES = frozenset(
    {
        "auth_user",
        "accounts_profile",
        "accounts_follow",
        "posts_post",
        "interactions_postlike",
        "interactions_comment",
        "interactions_commentlike",
        "interactions_postbookmark",
        "interactions_postshare",
        "interactions_postreport",
        "chat_conversation",
        "chat_conversation_participants",
        "chat_conversationsetting",
        "chat_message",
        "chat_messagedeletion",
        "chat_note",
    }
)
CREATED_AT_TABLES = frozenset(
    {
        "accounts_follow",
        "posts_post",
        "interactions_postlike",
        "interactions_comment",
        "interactions_commentlike",
        "interactions_postbookmark",
        "interactions_postshare",
        "interactions_postreport",
        "chat_conversation",
        "chat_message",
        "chat_messagedeletion",
        "chat_note",
    }
)
UPDATED_AT_TABLES = frozenset(
    {"posts_post", "chat_conversation", "chat_message"}
)
INSERT_DEFAULTS: dict[str, dict[str, object]] = {
    "auth_user": {
        "last_login": None,
        "is_superuser": False,
        "first_name": "",
        "last_name": "",
        "email": "",
        "is_staff": False,
        "is_active": True,
    },
    "accounts_profile": {
        "bio": "",
        "avatar": "",
        "avatar_color": 1,
        "language": "ru",
    },
    "posts_post": {
        "title": "",
        "author_display": "",
        "transliterations": {},
        "post_type": "poem",
        "source": "",
        "tags": "",
        "theme": "parchment",
        "font": "cormorant",
        "align": "left",
        "font_size": 19,
        "title_align": "center",
        "title_font_size": 23,
        "author_align": "right",
        "author_font_size": 14,
        "custom_background": None,
        "frame": "none",
        "frame_color": "#1C1F24",
    },
    "interactions_comment": {
        "likes_count": 0,
        "parent_id": None,
    },
    "interactions_postreport": {
        "details": "",
    },
    "chat_conversationsetting": {
        "is_pinned": False,
        "is_muted": False,
        "cleared_at": None,
    },
    "chat_message": {
        "text": "",
        "shared_post_id": None,
        "reply_to_id": None,
        "reactions": {},
        "is_edited": False,
        "is_pinned": False,
        "deleted_for_all": False,
        "is_read": False,
    },
    "chat_note": {
        "post_id": None,
    },
}
FILTER_OPERATORS = frozenset(
    {"eq", "neq", "gt", "gte", "lt", "lte", "like", "ilike", "in_", "is_"}
)
Filter = tuple[str, str, object]
Order = tuple[str, bool]


def get_supabase_client() -> Client:
    if not settings.SUPABASE_URL or not settings.SUPABASE_PUBLISHABLE_KEY:
        raise ImproperlyConfigured(
            "Set NEXT_PUBLIC_SUPABASE_URL and "
            "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY to use Supabase."
        )

    return create_client(
        settings.SUPABASE_URL,
        settings.SUPABASE_PUBLISHABLE_KEY,
    )


@lru_cache(maxsize=1)
def get_supabase_admin_client() -> Client:
    if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_ROLE_KEY:
        raise ImproperlyConfigured(
            "Set NEXT_PUBLIC_SUPABASE_URL and "
            "SUPABASE_SERVICE_ROLE_KEY to use the server-side Supabase API."
        )

    return create_client(
        settings.SUPABASE_URL,
        settings.SUPABASE_SERVICE_ROLE_KEY,
    )


def select_rows(query: SyncQueryRequestBuilder) -> list[dict[str, object]]:
    rows = query.execute().data
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise RuntimeError("Supabase returned an invalid table response.")
    return rows


def insert_row(query: SyncQueryRequestBuilder) -> dict[str, object]:
    rows = query.execute().data
    if (
        not isinstance(rows, list)
        or len(rows) != 1
        or not isinstance(rows[0], dict)
    ):
        raise RuntimeError("Supabase did not return the inserted row.")
    return rows[0]


def insert_rows(query: SyncQueryRequestBuilder) -> list[dict[str, object]]:
    rows = query.execute().data
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise RuntimeError("Supabase did not return the inserted rows.")
    return rows


def update_rows(query: SyncQueryRequestBuilder) -> list[dict[str, object]]:
    rows = query.execute().data
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise RuntimeError("Supabase returned an invalid update response.")
    return rows


def delete_rows(query: SyncQueryRequestBuilder) -> list[dict[str, object]]:
    rows = query.execute().data
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise RuntimeError("Supabase returned an invalid delete response.")
    return rows


def _validate_table(table: str) -> None:
    if table not in TABLES:
        raise ValueError(f"Unsupported Supabase table: {table}")


def _validate_column(column: str) -> None:
    if not re.fullmatch(r"[a-z][a-z0-9_]*", column):
        raise ValueError(f"Invalid Supabase column: {column}")


def _write_values(
    table: str,
    values: dict[str, object],
    *,
    creating: bool,
) -> dict[str, object]:
    result = dict(values)
    now = timezone.now().isoformat()
    if creating:
        for field, value in INSERT_DEFAULTS.get(table, {}).items():
            result.setdefault(field, value)
    if creating and table in CREATED_AT_TABLES:
        result.setdefault("created_at", now)
    if table in UPDATED_AT_TABLES:
        result.setdefault("updated_at", now)
    if creating and table == "auth_user":
        result.setdefault("date_joined", now)
    if creating and table == "chat_note":
        result.setdefault(
            "expires_at",
            (timezone.now() + timedelta(hours=24)).isoformat(),
        )
    return result


def _apply_filters(
    query: SyncSelectRequestBuilder,
    filters: Sequence[Filter],
) -> SyncSelectRequestBuilder:
    for column, operator, value in filters:
        _validate_column(column)
        if operator not in FILTER_OPERATORS:
            raise ValueError(f"Unsupported Supabase filter: {operator}")
        if operator == "eq":
            query = query.eq(column, value)
        elif operator == "neq":
            query = query.neq(column, value)
        elif operator == "gt":
            query = query.gt(column, value)
        elif operator == "gte":
            query = query.gte(column, value)
        elif operator == "lt":
            query = query.lt(column, value)
        elif operator == "lte":
            query = query.lte(column, value)
        elif operator == "like":
            query = query.like(column, value)
        elif operator == "ilike":
            query = query.ilike(column, value)
        elif operator == "in_":
            if (
                not isinstance(value, Sequence)
                or isinstance(value, (str, bytes))
                or not value
            ):
                raise ValueError(
                    "The Supabase in_ filter requires a non-empty sequence."
                )
            query = query.in_(column, list(value))
        else:
            query = query.is_(column, value)
    return query


def read_many(
    table: str,
    *,
    columns: str = "*",
    filters: Sequence[Filter] = (),
    order_by: Sequence[Order] = (),
    limit: int,
    offset: int = 0,
) -> list[dict[str, object]]:
    _validate_table(table)
    if limit < 1 or limit > 1000 or offset < 0:
        raise ValueError("Supabase pagination values must be between 0 and 1000.")
    query = _apply_filters(
        get_supabase_admin_client().table(table).select(columns),
        filters,
    )
    for column, descending in order_by:
        _validate_column(column)
        query = query.order(column, desc=descending)
    return select_rows(query.range(offset, offset + limit - 1))


def read_all(
    table: str,
    *,
    columns: str = "*",
    filters: Sequence[Filter] = (),
    order_by: Sequence[Order] = (),
    page_size: int = 1000,
) -> list[dict[str, object]]:
    if page_size < 1 or page_size > 1000:
        raise ValueError("Supabase page size must be between 1 and 1000.")
    rows = []
    offset = 0
    while True:
        page = read_many(
            table,
            columns=columns,
            filters=filters,
            order_by=order_by,
            limit=page_size,
            offset=offset,
        )
        rows.extend(page)
        if len(page) < page_size:
            return rows
        offset += page_size


def read_one(
    table: str,
    *,
    columns: str = "*",
    filters: Sequence[Filter],
) -> dict[str, object] | None:
    rows = read_many(table, columns=columns, filters=filters, limit=2)
    if len(rows) > 1:
        raise ImproperlyConfigured(
            f"Expected at most one row from Supabase table {table}."
        )
    return rows[0] if rows else None


def count_rows(
    table: str,
    *,
    filters: Sequence[Filter] = (),
) -> int:
    _validate_table(table)
    query = _apply_filters(
        get_supabase_admin_client()
        .table(table)
        .select("id", count="exact", head=True),
        filters,
    )
    count = query.execute().count
    if not isinstance(count, int):
        raise RuntimeError("Supabase did not return an exact row count.")
    return count


def create_record(table: str, values: dict[str, object]) -> dict[str, object]:
    _validate_table(table)
    return insert_row(
        get_supabase_admin_client()
        .table(table)
        .insert(_write_values(table, values, creating=True))
        .select("*")
    )


def create_records(
    table: str,
    values: Sequence[dict[str, object]],
) -> list[dict[str, object]]:
    _validate_table(table)
    if not values:
        raise ValueError("At least one Supabase record is required.")
    rows_to_insert = [
        _write_values(table, row, creating=True)
        for row in values
    ]
    return insert_rows(
        get_supabase_admin_client()
        .table(table)
        .insert(rows_to_insert)
        .select("*")
    )


def update_records(
    table: str,
    values: dict[str, object],
    *,
    filters: Sequence[Filter],
) -> list[dict[str, object]]:
    _validate_table(table)
    if not values or not filters:
        raise ValueError("Supabase updates require values and at least one filter.")
    query = _apply_filters(
        get_supabase_admin_client()
        .table(table)
        .update(_write_values(table, values, creating=False))
        .select("*"),
        filters,
    )
    return update_rows(query)


def delete_records(
    table: str,
    *,
    filters: Sequence[Filter],
) -> list[dict[str, object]]:
    _validate_table(table)
    if not filters:
        raise ValueError("Supabase deletes require at least one filter.")
    query = _apply_filters(
        get_supabase_admin_client().table(table).delete().select("*"),
        filters,
    )
    return delete_rows(query)


def upsert_record(
    table: str,
    values: dict[str, object],
    *,
    conflict_columns: Sequence[str],
) -> dict[str, object]:
    _validate_table(table)
    if not values or not conflict_columns:
        raise ValueError("Supabase upserts require values and conflict columns.")
    if table in CREATED_AT_TABLES and "created_at" not in values:
        raise ValueError("Upserts require an explicit created_at value.")
    if table == "auth_user" and "date_joined" not in values:
        raise ValueError("User upserts require an explicit date_joined value.")
    for column in conflict_columns:
        _validate_column(column)
    return insert_row(
        get_supabase_admin_client()
        .table(table)
        .upsert(
            _write_values(table, values, creating=False),
            on_conflict=",".join(conflict_columns),
        )
        .select("*")
    )


def _user_from_row(row: dict[str, object]) -> SupabaseUser:
    from accounts.supabase_auth import SupabaseUser

    return SupabaseUser({**row, "password": row.get("password", "")})


def get_user_by_id(user_id: int) -> SupabaseUser | None:
    row = read_one(
        "auth_user",
        columns=(
            "id,password,username,first_name,last_name,email,is_active,"
            "is_staff,is_superuser"
        ),
        filters=(("id", "eq", user_id),),
    )
    return _user_from_row(row) if row else None


def get_user_by_username(username: str) -> SupabaseUser | None:
    row = read_one(
        "auth_user",
        columns=(
            "id,password,username,first_name,last_name,email,is_active,"
            "is_staff,is_superuser"
        ),
        filters=(("username", "eq", username),),
    )
    return _user_from_row(row) if row else None


def list_users(
    *,
    limit: int,
    offset: int = 0,
) -> list[SupabaseUser]:
    rows = read_many(
        "auth_user",
        columns="id,username,first_name,last_name,email,is_active,is_staff,is_superuser",
        order_by=(("username", False),),
        limit=limit,
        offset=offset,
    )
    return [_user_from_row(row) for row in rows]


def list_all_users() -> list[SupabaseUser]:
    rows = read_all(
        "auth_user",
        columns=(
            "id,username,first_name,last_name,email,is_active,is_staff,is_superuser"
        ),
        order_by=(("username", False),),
    )
    return [_user_from_row(row) for row in rows]


def list_users_by_ids(user_ids: Sequence[int]) -> list[SupabaseUser]:
    if not user_ids:
        return []
    rows = read_all(
        "auth_user",
        columns=(
            "id,username,first_name,last_name,email,is_active,is_staff,is_superuser"
        ),
        filters=(("id", "in_", tuple(user_ids)),),
    )
    return [_user_from_row(row) for row in rows]


def list_profiles_by_user_ids(
    user_ids: Sequence[int],
) -> list[dict[str, object]]:
    if not user_ids:
        return []
    return read_all(
        "accounts_profile",
        columns="id,user_id,bio,avatar,avatar_color,language",
        filters=(("user_id", "in_", tuple(user_ids)),),
    )


def create_user(username: str, first_name: str, password: str) -> SupabaseUser:
    from django.contrib.auth.hashers import make_password

    row = create_record(
        "auth_user",
        {
            "username": username,
            "first_name": first_name,
            "password": make_password(password),
            "is_active": True,
            "is_staff": False,
            "is_superuser": False,
            "email": "",
        },
    )
    return _user_from_row(row)


def update_user(
    user: SupabaseUser,
    fields: dict[str, object],
) -> SupabaseUser:
    allowed_fields = {"first_name", "last_name", "email", "password"}
    if not fields or set(fields) - allowed_fields:
        raise ValueError("Unsupported user fields.")
    rows = update_records(
        "auth_user",
        fields,
        filters=(("id", "eq", user.pk),),
    )
    if len(rows) != 1:
        raise ImproperlyConfigured("The Supabase user record could not be updated.")
    for field in fields:
        setattr(user, field, fields[field])
    return user


def delete_user(user_id: int):
    return delete_records(
        "auth_user",
        filters=(("id", "eq", user_id),),
    )


def _profile_from_row(row: dict[str, object], user: SupabaseUser) -> Profile:
    from accounts.models import Profile

    profile = Profile(
        id=row.get("id"),
        user_id=user.pk,
        bio=row.get("bio", ""),
        avatar=row.get("avatar") or "",
        avatar_color=row.get("avatar_color", 1),
        language=row.get("language", "ru"),
    )
    profile._state.adding = False
    profile._state.fields_cache["user"] = user
    return profile


def get_profile(user: SupabaseUser) -> Profile:
    row = read_one(
        "accounts_profile",
        columns="id,user_id,bio,avatar,avatar_color,language",
        filters=(("user_id", "eq", user.pk),),
    )
    if row:
        return _profile_from_row(row, user)
    from accounts.models import Profile

    profile = Profile(user_id=user.pk, avatar_color=1, language="ru")
    profile._state.fields_cache["user"] = user
    return profile


def save_profile(profile: Profile) -> Profile:
    if profile.avatar and not profile.avatar._committed:
        profile.avatar.save(profile.avatar.name, profile.avatar.file, save=False)
    fields = {
        "bio": profile.bio,
        "avatar": profile.avatar.name if profile.avatar else "",
        "avatar_color": profile.avatar_color,
        "language": profile.language,
    }
    if profile.pk:
        rows = update_records(
            "accounts_profile",
            fields,
            filters=(
                ("id", "eq", profile.pk),
                ("user_id", "eq", profile.user_id),
            ),
        )
        if len(rows) != 1:
            raise ImproperlyConfigured("The Supabase profile could not be updated.")
        return _profile_from_row(rows[0], profile.user)
    row = create_record(
        "accounts_profile",
        {"user_id": profile.user_id, **fields},
    )
    return _profile_from_row(row, profile.user)


def create_profile(user: SupabaseUser) -> Profile:
    from accounts.models import Profile

    profile = Profile(user_id=user.pk, avatar_color=1, language="ru")
    profile._state.fields_cache["user"] = user
    return save_profile(profile)


def get_follow_rows(
    *,
    limit: int | None = None,
    offset: int = 0,
    **filters: int,
) -> list[dict[str, object]]:
    if set(filters) - {"follower_id", "following_id"}:
        raise ValueError("Unsupported follow filter.")
    query_filters = tuple(
        (field, "eq", value) for field, value in filters.items()
    )
    if limit is None:
        if offset:
            raise ValueError("An offset requires an explicit follow limit.")
        return read_all(
            "accounts_follow",
            columns="id,follower_id,following_id,created_at",
            filters=query_filters,
            order_by=(("created_at", True),),
        )
    return read_many(
        "accounts_follow",
        columns="id,follower_id,following_id,created_at",
        filters=query_filters,
        order_by=(("created_at", True),),
        limit=limit,
        offset=offset,
    )


def follow_exists(follower_id: int, following_id: int) -> bool:
    return read_one(
        "accounts_follow",
        columns="id",
        filters=(
            ("follower_id", "eq", follower_id),
            ("following_id", "eq", following_id),
        ),
    ) is not None


def toggle_follow(follower_id: int, following_id: int) -> bool:
    existing = read_one(
        "accounts_follow",
        columns="id",
        filters=(
            ("follower_id", "eq", follower_id),
            ("following_id", "eq", following_id),
        ),
    )
    if existing:
        delete_records(
            "accounts_follow",
            filters=(("id", "eq", existing["id"]),),
        )
        return False
    create_record(
        "accounts_follow",
        {"follower_id": follower_id, "following_id": following_id},
    )
    return True


def delete_follow(follower_id: int, following_id: int):
    return delete_records(
        "accounts_follow",
        filters=(
            ("follower_id", "eq", follower_id),
            ("following_id", "eq", following_id),
        ),
    )


def get_post(post_id: int) -> dict[str, object] | None:
    return read_one(
        "posts_post",
        filters=(("id", "eq", post_id),),
    )


def post_model_from_row(
    row: dict[str, object],
    *,
    author: SupabaseUser | None = None,
) -> Post:
    from posts.models import Post

    normalized = dict(row)
    for field in ("created_at", "updated_at"):
        value = normalized.get(field)
        if isinstance(value, str):
            parsed = parse_datetime(value)
            if parsed is None:
                raise RuntimeError(f"Invalid Supabase datetime in {field}.")
            normalized[field] = parsed
    post = Post(**normalized)
    post._state.adding = False
    if author is None:
        author = get_user_by_id(int(row["author_id"]))
    if author is None:
        raise ImproperlyConfigured("The Supabase post author does not exist.")
    post._state.fields_cache["author"] = author
    return post


def get_post_model(post_id: int) -> Post | None:
    row = get_post(post_id)
    return post_model_from_row(row) if row else None


def list_posts(
    *,
    author_id: int | None = None,
    limit: int,
    offset: int = 0,
) -> list[dict[str, object]]:
    filters = (("author_id", "eq", author_id),) if author_id is not None else ()
    return read_many(
        "posts_post",
        filters=filters,
        order_by=(("created_at", True), ("id", True)),
        limit=limit,
        offset=offset,
    )


def list_all_user_posts(user: SupabaseUser) -> list[Post]:
    rows = read_all(
        "posts_post",
        filters=(("author_id", "eq", user.pk),),
        order_by=(("created_at", True), ("id", True)),
    )
    return [post_model_from_row(row, author=user) for row in rows]


def create_post(values: dict[str, object]) -> dict[str, object]:
    return create_record("posts_post", values)


def update_post(
    post_id: int,
    values: dict[str, object],
    *,
    author_id: int | None = None,
) -> dict[str, object]:
    filters: tuple[Filter, ...] = (("id", "eq", post_id),)
    if author_id is not None:
        filters += (("author_id", "eq", author_id),)
    rows = update_records("posts_post", values, filters=filters)
    if len(rows) != 1:
        raise ImproperlyConfigured("The Supabase post could not be updated.")
    return rows[0]


def delete_post(post_id: int, *, author_id: int | None = None) -> list[dict[str, object]]:
    filters: tuple[Filter, ...] = (("id", "eq", post_id),)
    if author_id is not None:
        filters += (("author_id", "eq", author_id),)
    return delete_records("posts_post", filters=filters)


def list_post_related(
    table: str,
    post_ids: Sequence[int],
    *,
    columns: str = "*",
    order_by: Sequence[Order] = (),
    page_size: int = 1000,
) -> list[dict[str, object]]:
    foreign_key_by_table = {
        "interactions_postlike": "post_id",
        "interactions_comment": "post_id",
        "interactions_postbookmark": "post_id",
        "interactions_postshare": "post_id",
        "interactions_postreport": "post_id",
    }
    foreign_key = foreign_key_by_table.get(table)
    if foreign_key is None:
        raise ValueError(f"Unsupported post-related table: {table}")
    if not post_ids:
        return []
    return read_all(
        table,
        columns=columns,
        filters=((foreign_key, "in_", tuple(post_ids)),),
        order_by=order_by,
        page_size=page_size,
    )


def set_unique_relation(
    table: str,
    values: dict[str, object],
    *,
    unique_columns: Sequence[str],
    enabled: bool,
) -> bool:
    _validate_table(table)
    if not unique_columns:
        raise ValueError("Unique relation columns are required.")
    filters = tuple(
        (column, "eq", values[column])
        for column in unique_columns
        if column in values
    )
    if len(filters) != len(unique_columns):
        raise ValueError("Every unique relation column must have a value.")
    existing = read_one(table, columns="id", filters=filters)
    if enabled:
        if existing:
            return False
        create_record(table, values)
        return True
    if not existing:
        return False
    delete_records(table, filters=filters)
    return True


def create_comment(
    *,
    post_id: int,
    author_id: int,
    text: str,
    parent_id: int | None = None,
) -> dict[str, object]:
    return create_record(
        "interactions_comment",
        {
            "post_id": post_id,
            "author_id": author_id,
            "text": text,
            "parent_id": parent_id,
        },
    )


def list_comments(
    post_id: int,
    *,
    limit: int,
    offset: int = 0,
) -> list[dict[str, object]]:
    return read_many(
        "interactions_comment",
        filters=(("post_id", "eq", post_id),),
        order_by=(("created_at", False), ("id", False)),
        limit=limit,
        offset=offset,
    )


def set_post_like(post_id: int, user_id: int, *, liked: bool) -> bool:
    return set_unique_relation(
        "interactions_postlike",
        {"post_id": post_id, "user_id": user_id},
        unique_columns=("post_id", "user_id"),
        enabled=liked,
    )


def set_post_bookmark(post_id: int, user_id: int, *, bookmarked: bool) -> bool:
    return set_unique_relation(
        "interactions_postbookmark",
        {"post_id": post_id, "user_id": user_id},
        unique_columns=("post_id", "user_id"),
        enabled=bookmarked,
    )


def set_comment_like(comment_id: int, user_id: int, *, liked: bool) -> bool:
    return set_unique_relation(
        "interactions_commentlike",
        {"comment_id": comment_id, "user_id": user_id},
        unique_columns=("comment_id", "user_id"),
        enabled=liked,
    )


def create_post_share(post_id: int, user_id: int) -> dict[str, object]:
    return create_record(
        "interactions_postshare",
        {"post_id": post_id, "user_id": user_id},
    )


def create_post_report(
    post_id: int,
    reporter_id: int,
    reason: str,
    details: str,
) -> bool:
    existing = read_one(
        "interactions_postreport",
        columns="id",
        filters=(
            ("post_id", "eq", post_id),
            ("reporter_id", "eq", reporter_id),
        ),
    )
    if existing:
        return False
    create_record(
        "interactions_postreport",
        {
            "post_id": post_id,
            "reporter_id": reporter_id,
            "reason": reason,
            "details": details,
        },
    )
    return True


def get_conversation_ids(user_id: int) -> list[int]:
    rows = read_all(
        "chat_conversation_participants",
        columns="conversation_id",
        filters=(("user_id", "eq", user_id),),
    )
    return [int(row["conversation_id"]) for row in rows]


def get_direct_conversation_id(user_id: int, other_user_id: int) -> int | None:
    if user_id == other_user_id:
        return None
    participants = read_all(
        "chat_conversation_participants",
        columns="conversation_id,user_id",
        filters=(("user_id", "in_", (user_id, other_user_id)),),
    )
    by_conversation: dict[int, set[int]] = {}
    for row in participants:
        by_conversation.setdefault(row["conversation_id"], set()).add(
            row["user_id"]
        )
    matching_ids = [
        conversation_id
        for conversation_id, user_ids in by_conversation.items()
        if user_ids == {user_id, other_user_id}
    ]
    if not matching_ids:
        return None
    conversations = read_all(
        "chat_conversation",
        columns="id,updated_at",
        filters=(("id", "in_", tuple(matching_ids)),),
        order_by=(("updated_at", True), ("id", True)),
    )
    return int(conversations[0]["id"]) if conversations else None


def list_conversations(
    user_id: int,
    *,
    limit: int,
    offset: int = 0,
) -> list[dict[str, object]]:
    conversation_ids = get_conversation_ids(user_id)
    if not conversation_ids:
        return []
    return read_many(
        "chat_conversation",
        filters=(("id", "in_", tuple(conversation_ids)),),
        order_by=(("updated_at", True), ("id", True)),
        limit=limit,
        offset=offset,
    )


def list_conversation_participants(conversation_id: int) -> list[dict[str, object]]:
    return read_all(
        "chat_conversation_participants",
        filters=(("conversation_id", "eq", conversation_id),),
    )


def create_conversation(participant_ids: Sequence[int]) -> dict[str, object]:
    if len(set(participant_ids)) < 2:
        raise ValueError("A conversation requires at least two unique participants.")
    conversation = create_record("chat_conversation", {})
    create_records(
        "chat_conversation_participants",
        [
            {"conversation_id": conversation["id"], "user_id": user_id}
            for user_id in dict.fromkeys(participant_ids)
        ],
    )
    return conversation


def list_messages(
    conversation_id: int,
    *,
    limit: int,
    offset: int = 0,
) -> list[dict[str, object]]:
    return read_many(
        "chat_message",
        filters=(("conversation_id", "eq", conversation_id),),
        order_by=(("created_at", False), ("id", False)),
        limit=limit,
        offset=offset,
    )


def create_message(
    *,
    conversation_id: int,
    author_id: int,
    text: str = "",
    shared_post_id: int | None = None,
    reply_to_id: int | None = None,
) -> dict[str, object]:
    return create_record(
        "chat_message",
        {
            "conversation_id": conversation_id,
            "author_id": author_id,
            "text": text,
            "shared_post_id": shared_post_id,
            "reply_to_id": reply_to_id,
        },
    )


def update_message(message_id: int, values: dict[str, object]) -> dict[str, object]:
    rows = update_records(
        "chat_message",
        values,
        filters=(("id", "eq", message_id),),
    )
    if len(rows) != 1:
        raise ImproperlyConfigured("The Supabase message could not be updated.")
    return rows[0]


def list_notes(
    *,
    author_id: int | None = None,
    active_after: str | None = None,
    limit: int,
    offset: int = 0,
) -> list[dict[str, object]]:
    filters: tuple[Filter, ...] = ()
    if author_id is not None:
        filters += (("author_id", "eq", author_id),)
    if active_after is not None:
        filters += (("expires_at", "gt", active_after),)
    return read_many(
        "chat_note",
        filters=filters,
        order_by=(("created_at", True), ("id", True)),
        limit=limit,
        offset=offset,
    )


def save_note(
    *,
    note_id: int | None = None,
    author_id: int,
    text: str,
    post_id: int | None,
    expires_at: str,
) -> dict[str, object]:
    values = {
        "author_id": author_id,
        "text": text,
        "post_id": post_id,
        "expires_at": expires_at,
    }
    if note_id is None:
        return create_record("chat_note", values)
    rows = update_records(
        "chat_note",
        values,
        filters=(
            ("id", "eq", note_id),
            ("author_id", "eq", author_id),
        ),
    )
    if len(rows) != 1:
        raise ImproperlyConfigured("The Supabase note could not be updated.")
    return rows[0]
