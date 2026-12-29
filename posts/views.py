import hashlib
import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from accounts.decorators import login_required
from accounts.models import Follow, Profile
from config.supabase import (
    count_rows,
    create_comment,
    create_post_report,
    create_post_share,
    create_message,
    create_conversation,
    delete_post as api_delete_post,
    get_conversation_ids,
    get_follow_rows,
    get_profile,
    get_post_model,
    list_all_users,
    list_conversation_participants,
    list_users,
    list_post_related,
    list_posts,
    list_profiles_by_user_ids,
    list_users_by_ids,
    read_all,
    read_one,
    set_post_bookmark,
    set_post_like,
    update_post,
    update_records,
)
from chat.models import Conversation, Message
from interactions.models import Comment, PostBookmark, PostLike, PostReport, PostShare

from .forms import PostForm
from .models import Post
from .transliteration import GeminiTransliterationError, transliterate_text

SEARCH_AUTHOR_GRADIENTS = {
    1: "linear-gradient(135deg, #2D2926, #6C5A4B)",
    2: "linear-gradient(135deg, #B56E85, #6E3E5B)",
    3: "linear-gradient(135deg, #1D3557, #457B9D)",
    4: "linear-gradient(135deg, #C89666, #8C5B39)",
    5: "linear-gradient(135deg, #1B5E4B, #3C8D73)",
    6: "linear-gradient(135deg, #6B7280, #374151)",
}


def serialize_post(post, liked_post_ids=None, bookmarked_post_ids=None):
    liked_post_ids = liked_post_ids or set()
    bookmarked_post_ids = bookmarked_post_ids or set()
    return {
        "id": f"db-{post.pk}",
        "authorId": post.author.username,
        "type": post.post_type,
        "title": post.title,
        "source": post.source,
        "text": post.text,
        "tags": post.tag_list,
        "theme": post.theme,
        "font": post.font,
        "align": post.align,
        "fontSize": post.font_size,
        "date": post.created_at.strftime("%d.%m.%Y"),
        "likes": getattr(post, "likes_count", len(post.likes.all())),
        "shares": len(post.shares.all()),
        "comments": [{
            "id": f"c{comment.pk}",
            "authorId": comment.author.username,
            "text": comment.text,
            "time": comment.created_at.strftime("%d.%m.%Y"),
            "likes": 0,
        } for comment in post.comments.all()],
        "liked": post.pk in liked_post_ids,
        "bookmarked": post.pk in bookmarked_post_ids,
    }


def _post_by_id(post_id, *, author_id=None):
    if settings.SUPABASE_REST_MODE:
        post = get_post_model(post_id)
        if post is None or (
            author_id is not None and post.author_id != author_id
        ):
            raise Http404("Публикация не найдена.")
        return post
    filters = {"pk": post_id}
    if author_id is not None:
        filters["author"] = author_id
    return get_object_or_404(Post, **filters)


def serialize_search_author(user):
    profile = getattr(user, "profile", None)
    name = " ".join(part for part in (user.first_name, user.last_name) if part) or user.username
    return {
        "id": user.username,
        "name": name,
        "username": user.username,
        "initials": "".join(part[0] for part in name.split()[:2]).upper(),
        "bio": profile.bio if profile else "",
        "avatarUrl": profile.avatar.url if profile and profile.avatar else "",
        "gradient": SEARCH_AUTHOR_GRADIENTS.get(
            profile.avatar_color if profile else 1, SEARCH_AUTHOR_GRADIENTS[1]
        ),
        "followers": user.followers.count(),
        "following": user.following.count(),
    }


def _rest_datetime(value):
    parsed = parse_datetime(value)
    if parsed is None:
        raise RuntimeError("Supabase returned an invalid timestamp.")
    return parsed


def _rest_users(user_ids):
    unique_ids = set(user_ids)
    if not unique_ids:
        return {}
    users = list_users_by_ids(sorted(unique_ids))
    user_map = {user.pk: user for user in users}
    if set(user_map) != unique_ids:
        raise ImproperlyConfigured("A Supabase foreign key references a missing user.")
    profiles = list_profiles_by_user_ids(sorted(unique_ids))
    profile_map = {row["user_id"]: row for row in profiles}
    for user in users:
        row = profile_map.get(user.pk)
        if row:
            profile = Profile(
                id=row["id"],
                user_id=user.pk,
                bio=row["bio"],
                avatar=row["avatar"],
                avatar_color=row["avatar_color"],
                language=row["language"],
            )
            profile._state.adding = False
        else:
            profile = Profile(user_id=user.pk, avatar_color=1, language="ru")
        profile._state.fields_cache["user"] = user
        user.profile = profile
    return user_map


def _rest_serialize_posts(rows, user_id=None):
    post_ids = [row["id"] for row in rows]
    comments = list_post_related(
        "interactions_comment",
        post_ids,
        order_by=(("created_at", False), ("id", False)),
    )
    likes = list_post_related("interactions_postlike", post_ids)
    shares = list_post_related("interactions_postshare", post_ids)
    bookmarks = list_post_related("interactions_postbookmark", post_ids)
    author_ids = {row["author_id"] for row in rows}
    author_ids.update(row["author_id"] for row in comments)
    users = _rest_users(author_ids)
    comments_by_post = {}
    for comment in comments:
        comments_by_post.setdefault(comment["post_id"], []).append(comment)
    likes_by_post = {}
    for like in likes:
        likes_by_post.setdefault(like["post_id"], []).append(like)
    shares_by_post = {}
    for share in shares:
        shares_by_post.setdefault(share["post_id"], []).append(share)
    bookmarks_by_user = set()
    if user_id is not None:
        bookmarks_by_user = {
            row["post_id"] for row in bookmarks if row["user_id"] == user_id
        }
    liked_by_user = set()
    if user_id is not None:
        liked_by_user = {
            row["post_id"] for row in likes if row["user_id"] == user_id
        }

    result = []
    for post in rows:
        created_at = _rest_datetime(post["created_at"])
        author = users[post["author_id"]]
        post_comments = comments_by_post.get(post["id"], [])
        post_likes = likes_by_post.get(post["id"], [])
        post_shares = shares_by_post.get(post["id"], [])
        result.append(
            {
                "id": f"db-{post['id']}",
                "authorId": author.username,
                "type": post["post_type"],
                "title": post["title"],
                "source": post["source"],
                "text": post["text"],
                "tags": post["tags"].split(),
                "theme": post["theme"],
                "font": post["font"],
                "align": post["align"],
                "fontSize": post["font_size"],
                "date": created_at.strftime("%d.%m.%Y"),
                "likes": len(post_likes),
                "shares": len(post_shares),
                "comments": [
                    {
                        "id": f"c{comment['id']}",
                        "authorId": users[comment["author_id"]].username,
                        "text": comment["text"],
                        "time": _rest_datetime(comment["created_at"]).strftime("%d.%m.%Y"),
                        "likes": comment["likes_count"],
                    }
                    for comment in post_comments
                ],
                "liked": post["id"] in liked_by_user,
                "bookmarked": post["id"] in bookmarks_by_user,
            }
        )
    return result


class _RelatedRows(list):
    def all(self):
        return self

    def count(self):
        return len(self)

    def filter(self, **criteria):
        return _RelatedRows(
            row
            for row in self
            if all(getattr(row, field) == value for field, value in criteria.items())
        )

    def exists(self):
        return bool(self)


class _PostTemplateData:
    def __init__(self, post, comments):
        self._post = post
        self.comments = _RelatedRows(comments)

    def __getattr__(self, name):
        return getattr(self._post, name)


def optimized_posts():
    return (
        Post.objects.select_related("author")
        .prefetch_related("comments__author", "likes", "shares", "bookmarks")
        .annotate(
            likes_count=Count("likes", distinct=True),
            comments_count=Count("comments", distinct=True),
        )
        .order_by("-created_at", "-pk")
    )


def _rest_feed_page(user_id, page, page_size):
    rows = list_posts(
        limit=page_size + 1,
        offset=(page - 1) * page_size,
    )
    has_next = len(rows) > page_size
    visible_rows = rows[:page_size]
    return (
        _rest_serialize_posts(visible_rows, user_id=user_id),
        has_next,
    )


def _rest_feed(request):
    try:
        page = max(int(request.GET.get("page", 1)), 1)
    except (TypeError, ValueError):
        page = 1
    db_posts, has_next = _rest_feed_page(request.user.pk, page, 12)
    users = list_all_users()
    user_map = _rest_users([user.pk for user in users])
    follow_rows = get_follow_rows()
    following_ids = {
        row["following_id"]
        for row in follow_rows
        if row["follower_id"] == request.user.pk
    }
    followers_count_by_id = {}
    following_count_by_id = {}
    for row in follow_rows:
        followers_count_by_id[row["following_id"]] = (
            followers_count_by_id.get(row["following_id"], 0) + 1
        )
        following_count_by_id[row["follower_id"]] = (
            following_count_by_id.get(row["follower_id"], 0) + 1
        )

    gradients = {
        1: "linear-gradient(135deg, #2D2926, #6C5A4B)",
        2: "linear-gradient(135deg, #B56E85, #6E3E5B)",
        3: "linear-gradient(135deg, #1D3557, #457B9D)",
        4: "linear-gradient(135deg, #C89666, #8C5B39)",
        5: "linear-gradient(135deg, #1B5E4B, #3C8D73)",
        6: "linear-gradient(135deg, #6B7280, #374151)",
    }
    db_authors = []
    for user in users:
        profile = user_map[user.pk].profile
        name = " ".join(
            part for part in (user.first_name, user.last_name) if part
        ) or user.username
        db_authors.append(
            {
                "id": user.username,
                "userId": user.pk,
                "name": name,
                "username": user.username,
                "initials": "".join(part[0] for part in name.split()[:2]).upper(),
                "bio": profile.bio,
                "avatarUrl": profile.avatar.url if profile.avatar else "",
                "gradient": gradients.get(profile.avatar_color, gradients[1]),
                "followers": followers_count_by_id.get(user.pk, 0),
                "following": following_count_by_id.get(user.pk, 0),
                "is_following": user.pk in following_ids,
            }
        )
    liked_post_ids = {
        row["post_id"]
        for row in read_all(
            "interactions_postlike",
            columns="post_id",
            filters=(("user_id", "eq", request.user.pk),),
        )
    }
    bookmarked_post_ids = {
        row["post_id"]
        for row in read_all(
            "interactions_postbookmark",
            columns="post_id",
            filters=(("user_id", "eq", request.user.pk),),
        )
    }
    dump = lambda value: json.dumps(value, ensure_ascii=False).replace(
        "<", "\\u003C"
    ).replace(">", "\\u003E").replace("&", "\\u0026")
    return render(
        request,
        "posts/feed.html",
        {
            "active_nav": "feed",
            "db_posts_json": dump(db_posts),
            "db_authors_json": dump(db_authors),
            "db_state_json": dump(
                {
                    "currentUserId": request.user.username,
                    "followingIds": sorted(
                        user_map[user_id].username
                        for user_id in following_ids
                        if user_id in user_map
                    ),
                    "likedPostIds": [f"db-{pk}" for pk in liked_post_ids],
                    "bookmarkedPostIds": [
                        f"db-{pk}" for pk in bookmarked_post_ids
                    ],
                }
            ),
            "feed_has_next": has_next,
            "feed_next_page": page + 1 if has_next else None,
        },
    )


def _rest_search_page(user_id, page, page_size=6):
    offset = (page - 1) * page_size
    all_users = list_all_users()
    page_users = all_users[offset : offset + page_size]
    users_have_next = len(all_users) > offset + page_size
    post_rows = list_posts(limit=page_size + 1, offset=offset)
    posts_have_next = len(post_rows) > page_size
    post_rows = post_rows[:page_size]
    follow_rows = get_follow_rows()
    following_ids = {
        row["following_id"]
        for row in follow_rows
        if row["follower_id"] == user_id
    }
    followers_count_by_id = {}
    following_count_by_id = {}
    for row in follow_rows:
        followers_count_by_id[row["following_id"]] = (
            followers_count_by_id.get(row["following_id"], 0) + 1
        )
        following_count_by_id[row["follower_id"]] = (
            following_count_by_id.get(row["follower_id"], 0) + 1
        )
    user_ids = {user.pk for user in page_users}
    user_ids.update(row["author_id"] for row in post_rows)
    users = _rest_users(user_ids)
    post_ids = [row["id"] for row in post_rows]
    liked_ids = {
        row["post_id"]
        for row in list_post_related("interactions_postlike", post_ids)
        if row["user_id"] == user_id
    }
    bookmarked_ids = {
        row["post_id"]
        for row in list_post_related("interactions_postbookmark", post_ids)
        if row["user_id"] == user_id
    }
    authors = []
    for user in sorted(users.values(), key=lambda item: item.username):
        profile = user.profile
        name = " ".join(
            part for part in (user.first_name, user.last_name) if part
        ) or user.username
        authors.append(
            {
                "id": user.username,
                "name": name,
                "username": user.username,
                "initials": "".join(part[0] for part in name.split()[:2]).upper(),
                "bio": profile.bio,
                "avatarUrl": profile.avatar.url if profile.avatar else "",
                "gradient": SEARCH_AUTHOR_GRADIENTS.get(
                    profile.avatar_color, SEARCH_AUTHOR_GRADIENTS[1]
                ),
                "followers": followers_count_by_id.get(user.pk, 0),
                "following": following_count_by_id.get(user.pk, 0),
            }
        )
    return {
        "authors": authors,
        "search_author_ids": [user.username for user in page_users],
        "posts": _rest_serialize_posts(post_rows, user_id=user_id),
        "has_next": users_have_next or posts_have_next,
        "following_ids": following_ids,
        "liked_ids": liked_ids,
        "bookmarked_ids": bookmarked_ids,
    }


def _rest_matching_rows(table, fields, query, filters=(), order_by=()):
    if not query:
        return read_all(
            table,
            filters=filters,
            order_by=order_by,
        )
    rows_by_id = {}
    for field in fields:
        rows = read_all(
            table,
            filters=filters + ((field, "ilike", f"%{query}%"),),
            order_by=order_by,
        )
        rows_by_id.update((row["id"], row) for row in rows)
    return list(rows_by_id.values())


@login_required
def feed(request):
    if settings.SUPABASE_REST_MODE:
        return _rest_feed(request)
    db_posts = []
    db_authors = []
    following_ids = set(
        Follow.objects.filter(follower=request.user).values_list("following__username", flat=True)
    ) if request.user.is_authenticated else set()
    liked_post_ids = set(
        PostLike.objects.filter(user=request.user).values_list("post_id", flat=True)
    ) if request.user.is_authenticated else set()
    bookmarked_post_ids = set(
        PostBookmark.objects.filter(user=request.user).values_list("post_id", flat=True)
    ) if request.user.is_authenticated else set()

    if request.user.is_authenticated:
        profile = getattr(request.user, "profile", None)
        db_authors.append({
            "id": request.user.username,
            "userId": request.user.pk,
            "name": request.user.first_name or request.user.username,
            "username": request.user.username,
            "initials": "".join(part[0] for part in (request.user.first_name or request.user.username).split()[:2]).upper(),
            "bio": getattr(getattr(request.user, "profile", None), "bio", ""),
            "avatarUrl": profile.avatar.url if profile and profile.avatar else "",
            "gradient": "linear-gradient(135deg, #2D2926, #6C5A4B)",
            "followers": request.user.followers.count(),
            "following": request.user.following.count(),
        })

    gradients = {
        1: "linear-gradient(135deg, #2D2926, #6C5A4B)",
        2: "linear-gradient(135deg, #B56E85, #6E3E5B)",
        3: "linear-gradient(135deg, #1D3557, #457B9D)",
        4: "linear-gradient(135deg, #C89666, #8C5B39)",
        5: "linear-gradient(135deg, #1B5E4B, #3C8D73)",
        6: "linear-gradient(135deg, #6B7280, #374151)",
    }
    for user in get_user_model().objects.select_related("profile").all():
        if request.user.is_authenticated and user.pk == request.user.pk:
            continue
        profile = getattr(user, "profile", None)
        name = " ".join(part for part in (user.first_name, user.last_name) if part) or user.username
        db_authors.append({
            "id": user.username,
            "userId": user.pk,
            "name": name,
            "username": user.username,
            "initials": "".join(part[0] for part in name.split()[:2]).upper(),
            "bio": profile.bio if profile else "",
            "avatarUrl": profile.avatar.url if profile and profile.avatar else "",
            "gradient": gradients.get(profile.avatar_color if profile else 1, gradients[1]),
            "followers": user.followers.count(),
            "following": user.following.count(),
            "is_following": user.pk in following_ids,
        })
    page_obj = Paginator(optimized_posts(), 12).get_page(request.GET.get("page", 1))
    for post in page_obj.object_list:
        db_posts.append(serialize_post(post, liked_post_ids, bookmarked_post_ids))
    db_posts_json = json.dumps(db_posts, ensure_ascii=False).replace("<", "\\u003C").replace(">", "\\u003E").replace("&", "\\u0026")
    db_authors_json = json.dumps(db_authors, ensure_ascii=False).replace("<", "\\u003C").replace(">", "\\u003E").replace("&", "\\u0026")
    db_state = json.dumps({
        "currentUserId": request.user.username if request.user.is_authenticated else "",
        "followingIds": sorted(following_ids),
        "likedPostIds": [f"db-{pk}" for pk in liked_post_ids],
        "bookmarkedPostIds": [f"db-{pk}" for pk in bookmarked_post_ids],
    }, ensure_ascii=False)
    return render(
        request,
        "posts/feed.html",
        {
            "active_nav": "feed",
            "db_posts_json": db_posts_json,
            "db_authors_json": db_authors_json,
            "db_state_json": db_state,
            "feed_has_next": page_obj.has_next(),
            "feed_next_page": page_obj.next_page_number() if page_obj.has_next() else None,
        },
    )


@login_required
def search(request):
    if settings.SUPABASE_REST_MODE:
        data = _rest_search_page(request.user.pk, 1)
        dump = lambda value: json.dumps(value, ensure_ascii=False).replace(
            "<", "\\u003C"
        ).replace(">", "\\u003E").replace("&", "\\u0026")
        users = _rest_users(data["following_ids"])
        return render(
            request,
            "posts/search.html",
            {
                "active_nav": "search",
                "db_authors_json": dump(data["authors"]),
                "search_author_ids_json": dump(data["search_author_ids"]),
                "db_posts_json": dump(data["posts"]),
                "search_has_next": data["has_next"],
                "search_next_page": 2 if data["has_next"] else None,
                "db_state_json": dump(
                    {
                        "currentUserId": request.user.username,
                        "followingIds": [
                            users[user_id].username
                            for user_id in data["following_ids"]
                            if user_id in users
                        ],
                        "likedPostIds": [
                            f"db-{pk}" for pk in data["liked_ids"]
                        ],
                        "bookmarkedPostIds": [
                            f"db-{pk}" for pk in data["bookmarked_ids"]
                        ],
                    }
                ),
            },
        )
    user_model = get_user_model()
    authors_page = Paginator(
        user_model.objects.select_related("profile").order_by("username"), 6
    ).get_page(1)
    posts_page = Paginator(optimized_posts(), 6).get_page(1)
    post_ids = [post.pk for post in posts_page.object_list]
    liked_post_ids = set(
        PostLike.objects.filter(user=request.user, post_id__in=post_ids).values_list("post_id", flat=True)
    )
    bookmarked_post_ids = set(
        PostBookmark.objects.filter(user=request.user, post_id__in=post_ids).values_list("post_id", flat=True)
    )
    following_ids = set(
        Follow.objects.filter(follower=request.user).values_list("following_id", flat=True)
    )
    search_author_ids = [user.username for user in authors_page.object_list]
    included_author_ids = set(search_author_ids)
    included_author_ids.update(post.author_id for post in posts_page.object_list)
    authors = user_model.objects.select_related("profile").filter(
        username__in=included_author_ids
    ).order_by("username")
    has_next = authors_page.has_next() or posts_page.has_next()
    dump = lambda value: json.dumps(value, ensure_ascii=False).replace("<", "\\u003C").replace(">", "\\u003E").replace("&", "\\u0026")
    return render(request, "posts/search.html", {
        "active_nav": "search",
        "db_authors_json": dump([serialize_search_author(user) for user in authors]),
        "search_author_ids_json": dump(search_author_ids),
        "db_posts_json": dump([
            serialize_post(post, liked_post_ids, bookmarked_post_ids)
            for post in posts_page.object_list
        ]),
        "search_has_next": has_next,
        "search_next_page": 2 if has_next else None,
        "db_state_json": dump({
            "currentUserId": request.user.username,
            "followingIds": list(user_model.objects.filter(pk__in=following_ids).values_list("username", flat=True)),
            "likedPostIds": [f"db-{pk}" for pk in liked_post_ids],
            "bookmarkedPostIds": [f"db-{pk}" for pk in bookmarked_post_ids],
        }),
    })


@login_required
def search_page(request):
    try:
        page_number = max(int(request.GET.get("page", 2)), 1)
    except (TypeError, ValueError):
        page_number = 2
    if settings.SUPABASE_REST_MODE:
        data = _rest_search_page(request.user.pk, page_number)
        return JsonResponse(
            {
                "authors": data["authors"],
                "search_author_ids": data["search_author_ids"],
                "posts": data["posts"],
                "has_next": data["has_next"],
                "next_page": page_number + 1 if data["has_next"] else None,
            }
        )
    user_model = get_user_model()
    authors_paginator = Paginator(
        user_model.objects.select_related("profile").order_by("username"), 6
    )
    posts_paginator = Paginator(optimized_posts(), 6)
    authors_page = (
        authors_paginator.page(page_number)
        if page_number <= authors_paginator.num_pages
        else None
    )
    posts_page = (
        posts_paginator.page(page_number)
        if page_number <= posts_paginator.num_pages
        else None
    )
    page_authors = authors_page.object_list if authors_page else []
    page_posts = posts_page.object_list if posts_page else []
    post_ids = [post.pk for post in page_posts]
    liked_post_ids = set(
        PostLike.objects.filter(user=request.user, post_id__in=post_ids).values_list("post_id", flat=True)
    )
    bookmarked_post_ids = set(
        PostBookmark.objects.filter(user=request.user, post_id__in=post_ids).values_list("post_id", flat=True)
    )
    has_next = bool(
        (authors_page and authors_page.has_next())
        or (posts_page and posts_page.has_next())
    )
    search_author_ids = [user.username for user in page_authors]
    included_author_ids = set(search_author_ids)
    included_author_ids.update(post.author_id for post in page_posts)
    authors = user_model.objects.select_related("profile").filter(
        username__in=included_author_ids
    ).order_by("username")
    return JsonResponse({
        "authors": [serialize_search_author(user) for user in authors],
        "search_author_ids": search_author_ids,
        "posts": [serialize_post(post, liked_post_ids, bookmarked_post_ids) for post in page_posts],
        "has_next": has_next,
        "next_page": page_number + 1 if has_next else None,
    })


@login_required
def feed_page(request):
    if settings.SUPABASE_REST_MODE:
        try:
            page = max(int(request.GET.get("page", 1)), 1)
        except (TypeError, ValueError):
            page = 1
        posts, has_next = _rest_feed_page(request.user.pk, page, 12)
        return JsonResponse(
            {
                "posts": posts,
                "has_next": has_next,
                "next_page": page + 1 if has_next else None,
            }
        )
    liked_post_ids = set(PostLike.objects.filter(user=request.user).values_list("post_id", flat=True))
    bookmarked_post_ids = set(PostBookmark.objects.filter(user=request.user).values_list("post_id", flat=True))
    page_obj = Paginator(optimized_posts(), 12).get_page(request.GET.get("page", 1))
    return JsonResponse({
        "posts": [serialize_post(post, liked_post_ids, bookmarked_post_ids) for post in page_obj.object_list],
        "has_next": page_obj.has_next(),
        "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
    })


@login_required
def search_api(request):
    query = request.GET.get("q", "").strip()
    post_type = request.GET.get("type", "").strip()
    if settings.SUPABASE_REST_MODE:
        try:
            page_number = max(int(request.GET.get("page", 1)), 1)
        except (TypeError, ValueError):
            page_number = 1
        post_filters = (
            (("post_type", "eq", post_type),)
            if post_type
            else ()
        )
        post_rows = _rest_matching_rows(
            "posts_post",
            ("title", "text", "tags"),
            query,
            filters=post_filters,
            order_by=(("created_at", True), ("id", True)),
        )
        post_rows.sort(
            key=lambda row: (row["created_at"], row["id"]),
            reverse=True,
        )
        start = (page_number - 1) * 12
        visible_posts = post_rows[start : start + 13]
        has_next = len(visible_posts) > 12
        visible_posts = visible_posts[:12]

        user_rows = _rest_matching_rows(
            "auth_user",
            ("username", "first_name", "last_name"),
            query,
            order_by=(("username", False),),
        )
        profile_rows = _rest_matching_rows(
            "accounts_profile",
            ("bio",),
            query,
        )
        user_ids = {row["id"] for row in user_rows}
        user_ids.update(row["user_id"] for row in profile_rows)
        users = _rest_users(user_ids)
        follow_rows = get_follow_rows(follower_id=request.user.pk)
        following_ids = {row["following_id"] for row in follow_rows}
        profiles = [
            {
                "id": user.pk,
                "username": user.username,
                "name": user.first_name or user.username,
                "bio": user.profile.bio,
                "is_following": user.pk in following_ids,
            }
            for user in sorted(users.values(), key=lambda item: item.username)[:50]
        ]
        post_users = _rest_users(
            [row["author_id"] for row in visible_posts]
        )
        posts = []
        for row in visible_posts:
            created_at = _rest_datetime(row["created_at"])
            posts.append(
                {
                    "id": row["id"],
                    "author": post_users[row["author_id"]].username,
                    "type": row["post_type"],
                    "title": row["title"],
                    "text": row["text"],
                    "tags": row["tags"].split(),
                    "created_at": created_at.isoformat(),
                }
            )
        return JsonResponse(
            {
                "posts": posts,
                "profiles": profiles,
                "has_next": has_next,
                "next_page": page_number + 1 if has_next else None,
            }
        )
    posts_qs = optimized_posts()
    if query:
        posts_qs = posts_qs.filter(
            Q(title__icontains=query)
            | Q(text__icontains=query)
            | Q(tags__icontains=query)
        )
    if post_type:
        posts_qs = posts_qs.filter(post_type=post_type)

    User = get_user_model()
    profiles_qs = User.objects.select_related("profile").all()
    if query:
        profiles_qs = profiles_qs.filter(
            Q(username__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(profile__bio__icontains=query)
        )

    following_ids = set(
        Follow.objects.filter(follower=request.user).values_list("following_id", flat=True)
    )
    page_obj = Paginator(posts_qs, 12).get_page(request.GET.get("page", 1))
    posts = [
        {
            "id": post.pk,
            "author": post.author.username,
            "type": post.post_type,
            "title": post.title,
            "text": post.text,
            "tags": post.tag_list,
            "created_at": post.created_at.isoformat(),
        }
        for post in page_obj.object_list
    ]
    profiles = [
        {
            "id": user.pk,
            "username": user.username,
            "name": user.first_name or user.username,
            "bio": getattr(getattr(user, "profile", None), "bio", ""),
            "is_following": user.pk in following_ids,
        }
        for user in profiles_qs[:50]
    ]
    return JsonResponse({
        "posts": posts,
        "profiles": profiles,
        "has_next": page_obj.has_next(),
        "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
    })


@login_required
def chats(request):
    return render(request, "posts/chats.html", {"active_nav": "chats"})


def post_detail(request, pk):
    if settings.SUPABASE_REST_MODE:
        post = _post_by_id(pk)
        comment_rows = read_all(
            "interactions_comment",
            columns="id,post_id,author_id,text,parent_id,likes_count,created_at",
            filters=(("post_id", "eq", post.pk),),
            order_by=(("created_at", False), ("id", False)),
        )
        comment_users = _rest_users(
            [row["author_id"] for row in comment_rows]
            + [post.author_id]
        )
        comments = []
        for row in comment_rows:
            comment = Comment(**row)
            comment.created_at = parse_datetime(row["created_at"])
            comment._state.adding = False
            comment._state.fields_cache["author"] = comment_users[row["author_id"]]
            comments.append(comment)
        post = _PostTemplateData(post, comments)
        is_own_profile = request.user.pk == post.author_id
        is_liked = read_one(
            "interactions_postlike",
            columns="id",
            filters=(
                ("post_id", "eq", post.pk),
                ("user_id", "eq", request.user.pk),
            ),
        ) is not None
        is_bookmarked = read_one(
            "interactions_postbookmark",
            columns="id",
            filters=(
                ("post_id", "eq", post.pk),
                ("user_id", "eq", request.user.pk),
            ),
        ) is not None
        recipients = [
            user
            for user in list_users(limit=51)
            if user.pk != request.user.pk
        ][:50]
        return render(
            request,
            "posts/detail.html",
            {
                "post": post,
                "author_profile": get_profile(post.author),
                "display_name": post.author.first_name or post.author.username,
                "is_own_profile": is_own_profile,
                "is_liked": is_liked,
                "likes_count": count_rows(
                    "interactions_postlike",
                    filters=(("post_id", "eq", post.pk),),
                ),
                "is_bookmarked": is_bookmarked,
                "shares_count": count_rows(
                    "interactions_postshare",
                    filters=(("post_id", "eq", post.pk),),
                ),
                "share_recipients": recipients,
                "active_nav": "profile",
            },
        )
    post = get_object_or_404(
        Post.objects.select_related("author").prefetch_related(
            "likes",
            "comments__author",
            "shares",
            "bookmarks",
        ),
        pk=pk,
    )
    author_profile = Profile.objects.filter(user=post.author).first()
    is_own_profile = (
        request.user.is_authenticated and request.user.pk == post.author_id
    )
    is_liked = (
        request.user.is_authenticated
        and post.likes.filter(user=request.user).exists()
    )
    is_bookmarked = (
        request.user.is_authenticated
        and post.bookmarks.filter(user=request.user).exists()
    )
    return render(
        request,
        "posts/detail.html",
        {
            "post": post,
            "author_profile": author_profile,
            "display_name": post.author.first_name or post.author.username,
            "is_own_profile": is_own_profile,
            "is_liked": is_liked,
            "likes_count": post.likes.count(),
            "is_bookmarked": is_bookmarked,
            "shares_count": post.shares.count(),
            "share_recipients": get_user_model().objects.exclude(pk=request.user.pk).order_by("username")[:50]
            if request.user.is_authenticated else [],
            "active_nav": "profile",
        },
    )


@login_required
@require_POST
def toggle_post_like(request, pk):
    if settings.SUPABASE_REST_MODE:
        post = _post_by_id(pk)
        current = read_one(
            "interactions_postlike",
            columns="id",
            filters=(
                ("post_id", "eq", post.pk),
                ("user_id", "eq", request.user.pk),
            ),
        )
        set_post_like(post.pk, request.user.pk, liked=current is None)
        return redirect("posts:detail", pk=post.pk)
    post = get_object_or_404(Post, pk=pk)
    like, created = PostLike.objects.get_or_create(post=post, user=request.user)
    if not created:
        like.delete()
    return redirect("posts:detail", pk=post.pk)


@login_required
@require_POST
def toggle_post_like_json(request, pk):
    if settings.SUPABASE_REST_MODE:
        post = _post_by_id(pk)
        current = read_one(
            "interactions_postlike",
            columns="id",
            filters=(
                ("post_id", "eq", post.pk),
                ("user_id", "eq", request.user.pk),
            ),
        )
        liked = current is None
        set_post_like(post.pk, request.user.pk, liked=liked)
        return JsonResponse(
            {
                "ok": True,
                "liked": liked,
                "likes": count_rows(
                    "interactions_postlike",
                    filters=(("post_id", "eq", post.pk),),
                ),
            }
        )
    post = get_object_or_404(Post, pk=pk)
    like, created = PostLike.objects.get_or_create(post=post, user=request.user)
    if not created:
        like.delete()
    return JsonResponse({
        "ok": True,
        "liked": created,
        "likes": post.likes.count(),
    })


@login_required
@require_POST
def toggle_post_bookmark(request, pk):
    if settings.SUPABASE_REST_MODE:
        post = _post_by_id(pk)
        current = read_one(
            "interactions_postbookmark",
            columns="id",
            filters=(
                ("post_id", "eq", post.pk),
                ("user_id", "eq", request.user.pk),
            ),
        )
        bookmarked = current is None
        set_post_bookmark(post.pk, request.user.pk, bookmarked=bookmarked)
        return JsonResponse({"ok": True, "bookmarked": bookmarked})
    post = get_object_or_404(Post, pk=pk)
    bookmark, created = PostBookmark.objects.get_or_create(post=post, user=request.user)
    if not created:
        bookmark.delete()
    return JsonResponse({
        "ok": True,
        "bookmarked": created,
    })


@login_required
@require_POST
def report_post(request, pk):
    if settings.SUPABASE_REST_MODE:
        post = _post_by_id(pk)
        if post.author_id == request.user.pk:
            return JsonResponse({"ok": False, "error": "Нельзя пожаловаться на собственную публикацию."}, status=400)

        reason = request.POST.get("reason", "")
        if reason not in PostReport.Reason.values:
            return JsonResponse({"ok": False, "error": "Выберите причину жалобы."}, status=400)
        details = request.POST.get("details", "").strip()
        if len(details) > 500:
            return JsonResponse({"ok": False, "error": "Комментарий не должен превышать 500 символов."}, status=400)
        created = create_post_report(
            post.pk,
            request.user.pk,
            reason=reason,
            details=details,
        )
        return JsonResponse({"ok": True, "created": created})
    post = get_object_or_404(Post, pk=pk)
    if post.author_id == request.user.pk:
        return JsonResponse({"ok": False, "error": "Нельзя пожаловаться на собственную публикацию."}, status=400)

    reason = request.POST.get("reason", "")
    if reason not in PostReport.Reason.values:
        return JsonResponse({"ok": False, "error": "Выберите причину жалобы."}, status=400)

    details = request.POST.get("details", "").strip()
    if len(details) > 500:
        return JsonResponse({"ok": False, "error": "Комментарий не должен превышать 500 символов."}, status=400)

    _, created = PostReport.objects.get_or_create(
        post=post,
        reporter=request.user,
        defaults={"reason": reason, "details": details},
    )
    return JsonResponse({"ok": True, "created": created})


@login_required
@require_POST
def record_post_share(request, pk):
    if settings.SUPABASE_REST_MODE:
        post = _post_by_id(pk)
        try:
            data = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            data = request.POST

        recipient_value = data.get("recipient_id")
        conversation_value = data.get("conversation_id")
        comment = str(data.get("text", data.get("comment", ""))).strip()
        conversation_id = None
        recipient_id = None
        if recipient_value:
            try:
                recipient_id = int(recipient_value)
            except (TypeError, ValueError):
                return JsonResponse({"ok": False, "error": "Некорректный получатель."}, status=400)
            if recipient_id == request.user.pk:
                return JsonResponse({"ok": False, "error": "Нельзя отправить публикацию самому себе."}, status=400)
            if not list_users_by_ids([recipient_id]):
                raise Http404("Получатель не найден.")

        if conversation_value:
            try:
                conversation_id = int(conversation_value)
            except (TypeError, ValueError):
                return JsonResponse({"ok": False, "error": "Некорректный чат."}, status=400)
            if conversation_id not in get_conversation_ids(request.user.pk):
                raise Http404("Чат не найден.")
            participant_ids = {
                row["user_id"]
                for row in list_conversation_participants(conversation_id)
            }
            if recipient_id is not None and recipient_id not in participant_ids:
                return JsonResponse({"ok": False, "error": "Получатель не состоит в этом чате."}, status=400)
        elif recipient_id is not None:
            candidates = get_conversation_ids(request.user.pk)
            for candidate_id in candidates:
                participant_ids = {
                    row["user_id"]
                    for row in list_conversation_participants(candidate_id)
                }
                if participant_ids == {request.user.pk, recipient_id}:
                    conversation_id = candidate_id
                    break

        create_post_share(post.pk, request.user.pk)
        if recipient_id is not None and conversation_id is None:
            conversation_id = create_conversation(
                [request.user.pk, recipient_id]
            )["id"]
        if conversation_id is not None:
            create_message(
                conversation_id=conversation_id,
                author_id=request.user.pk,
                text=comment,
                shared_post_id=post.pk,
            )
            update_records(
                "chat_conversation",
                {"updated_at": timezone.now().isoformat()},
                filters=(("id", "eq", conversation_id),),
            )
        shares_count = count_rows(
            "interactions_postshare",
            filters=(("post_id", "eq", post.pk),),
        )
        response = {"ok": True, "shares": shares_count, "shares_count": shares_count}
        if conversation_id is not None:
            response["conversation_id"] = conversation_id
        return JsonResponse(response)
    post = get_object_or_404(Post, pk=pk)
    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        data = request.POST

    recipient_id = data.get("recipient_id")
    conversation_id = data.get("conversation_id")
    comment = str(data.get("text", data.get("comment", ""))).strip()
    conversation = None

    if conversation_id:
        conversation = get_object_or_404(
            Conversation.objects.filter(participants=request.user),
            pk=conversation_id,
        )
        if recipient_id:
            recipient = get_object_or_404(get_user_model(), pk=recipient_id)
            if recipient.pk == request.user.pk or not conversation.participants.filter(pk=recipient.pk).exists():
                return JsonResponse({"ok": False, "error": "Получатель не состоит в этом чате."}, status=400)
    elif recipient_id:
        recipient = get_object_or_404(get_user_model(), pk=recipient_id)
        if recipient.pk == request.user.pk:
            return JsonResponse({"ok": False, "error": "Нельзя отправить публикацию самому себе."}, status=400)
        candidates = (
            Conversation.objects.filter(participants=request.user)
            .filter(participants=recipient)
            .distinct()
            .prefetch_related("participants")
        )
        conversation = next(
            (
                candidate
                for candidate in candidates
                if set(candidate.participants.values_list("pk", flat=True))
                == {request.user.pk, recipient.pk}
            ),
            None,
        )

    with transaction.atomic():
        PostShare.objects.create(post=post, user=request.user)
        if recipient_id and conversation is None:
            conversation = Conversation.objects.create()
            conversation.participants.add(request.user, recipient)
        if conversation:
            Message.objects.create(
                conversation=conversation,
                author=request.user,
                text=comment,
                shared_post=post,
            )
            conversation.save(update_fields=["updated_at"])
        shares_count = post.shares.count()

    response = {"ok": True, "shares": shares_count, "shares_count": shares_count}
    if conversation:
        response["conversation_id"] = conversation.pk
    return JsonResponse(response)


@login_required
@require_POST
def add_post_comment(request, pk):
    if settings.SUPABASE_REST_MODE:
        post = _post_by_id(pk)
        text = request.POST.get("text", "").strip()
        if not text:
            return JsonResponse({"ok": False, "error": "Введите комментарий."}, status=400)
        row = create_comment(
            post_id=post.pk,
            author_id=request.user.pk,
            text=text,
        )
        return JsonResponse(
            {
                "ok": True,
                "comment": {
                    "id": f"c{row['id']}",
                    "authorId": request.user.username,
                    "text": row["text"],
                    "time": "только что",
                    "likes": row["likes_count"],
                },
            }
        )
    post = get_object_or_404(Post, pk=pk)
    text = request.POST.get("text", "").strip()
    if not text:
        return JsonResponse({"ok": False, "error": "Введите комментарий."}, status=400)
    comment = Comment.objects.create(post=post, author=request.user, text=text)
    return JsonResponse({
        "ok": True,
        "comment": {
            "id": f"c{comment.pk}",
            "authorId": comment.author.username,
            "text": comment.text,
            "time": "только что",
            "likes": 0,
        },
    })


@login_required
@require_POST
def transliterate_post(request, pk):
    post = _post_by_id(pk) if settings.SUPABASE_REST_MODE else get_object_or_404(Post, pk=pk)
    text_hash = hashlib.sha256(post.text.encode("utf-8")).hexdigest()
    cache = post.transliterations if isinstance(post.transliterations, dict) else {}
    cached_data = cache.get("data")
    if (
        cache.get("text_hash") == text_hash
        and isinstance(cached_data, dict)
        and all(
            isinstance(cached_data.get(key), str) and cached_data[key]
            for key in ("tg", "lat", "fa")
        )
    ):
        return JsonResponse({"ok": True, "data": cached_data, "cached": True})

    if not settings.GEMINI_API_KEY:
        return JsonResponse(
            {"ok": False, "error": "Транслитерация временно недоступна: не настроен GEMINI_API_KEY."},
            status=503,
        )

    try:
        data = transliterate_text(
            post.text,
            api_key=settings.GEMINI_API_KEY,
            model=settings.GEMINI_MODEL,
        )
    except GeminiTransliterationError as error:
        return JsonResponse(
            {"ok": False, "error": f"Не удалось выполнить транслитерацию: {error}"},
            status=502,
        )
    post.transliterations = {"text_hash": text_hash, "data": data}
    if settings.SUPABASE_REST_MODE:
        update_post(post.pk, {"transliterations": post.transliterations})
    else:
        post.save(update_fields=["transliterations"])
    return JsonResponse({"ok": True, "data": data, "cached": False})


@login_required
def create_post(request):
    if request.method == "POST":
        form = PostForm(request.POST)
        if form.is_valid():
            if settings.SUPABASE_REST_MODE:
                post = form.save(commit=False)
                post.author_id = request.user.pk
                post._state.fields_cache["author"] = request.user
                post = form.save()
            else:
                post = form.save(commit=False)
                post.author = request.user
                post.save()
            messages.success(request, "Публикация опубликована.")
            return redirect("accounts:my-profile")
    else:
        form = PostForm()

    return render(
        request,
        "posts/create.html",
        {"form": form, "active_nav": "create"},
    )


@login_required
def edit_post(request, pk):
    post = _post_by_id(pk, author_id=request.user.pk)
    if request.method == "POST":
        form = PostForm(request.POST, instance=post)
        if form.is_valid():
            post = form.save()
            messages.success(request, "Публикация обновлена.")
            return redirect("posts:detail", pk=post.pk)
    else:
        form = PostForm(instance=post)

    return render(
        request,
        "posts/create.html",
        {
            "form": form,
            "post": post,
            "editing": True,
            "active_nav": "create",
        },
    )


@login_required
@require_POST
def delete_post(request, pk):
    post = _post_by_id(pk, author_id=request.user.pk)
    if settings.SUPABASE_REST_MODE:
        deleted = api_delete_post(post.pk, author_id=request.user.pk)
        if not deleted:
            raise Http404("Публикация не найдена.")
    else:
        post.delete()
    messages.success(request, "Публикация удалена.")
    return redirect("accounts:my-profile")
