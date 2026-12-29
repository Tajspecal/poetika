import hashlib
import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import login_required
from accounts.models import Follow, Profile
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


@login_required
def feed(request):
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
    post = get_object_or_404(Post, pk=pk)
    like, created = PostLike.objects.get_or_create(post=post, user=request.user)
    if not created:
        like.delete()
    return redirect("posts:detail", pk=post.pk)


@login_required
@require_POST
def toggle_post_like_json(request, pk):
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
    post = get_object_or_404(Post, pk=pk)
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
    post.save(update_fields=["transliterations"])
    return JsonResponse({"ok": True, "data": data, "cached": False})


@login_required
def create_post(request):
    if request.method == "POST":
        form = PostForm(request.POST)
        if form.is_valid():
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
    post = get_object_or_404(Post, pk=pk, author=request.user)
    if request.method == "POST":
        form = PostForm(request.POST, instance=post)
        if form.is_valid():
            form.save()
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
    post = get_object_or_404(Post, pk=pk, author=request.user)
    post.delete()
    messages.success(request, "Публикация удалена.")
    return redirect("accounts:my-profile")
