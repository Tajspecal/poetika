import json
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.db.models import Prefetch
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from django.views.decorators.http import require_POST, require_http_methods

from accounts.decorators import login_required
from accounts.models import Profile
from config.supabase import (
    create_conversation,
    create_message,
    delete_records,
    get_direct_conversation_id,
    get_conversation_ids,
    get_follow_rows,
    get_profile,
    get_post_model,
    list_all_user_posts,
    list_conversation_participants,
    list_messages,
    list_notes,
    list_posts,
    list_profiles_by_user_ids,
    list_users,
    list_users_by_ids,
    read_all,
    read_many,
    read_one,
    save_note,
    update_records,
)
from posts.models import Post

from .models import Conversation, Message, Note


User = get_user_model()


def chat_date_label(created_at):
    created = timezone.localtime(created_at)
    today = timezone.localdate()
    if created.date() == today:
        return "Сегодня"
    if created.date() == today - timedelta(days=1):
        return "Вчера"
    months = (
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря",
    )
    label = f"{created.day} {months[created.month - 1]}"
    if created.year != today.year:
        label += f" {created.year}"
    return label


def _rest_users(user_ids):
    unique_ids = set(user_ids)
    if not unique_ids:
        return {}
    users = list_users_by_ids(sorted(unique_ids))
    user_map = {user.pk: user for user in users}
    if set(user_map) != unique_ids:
        raise ImproperlyConfigured("A Supabase foreign key references a missing user.")
    profiles = list_profiles_by_user_ids(sorted(unique_ids))
    profiles_by_user = {row["user_id"]: row for row in profiles}
    for user in users:
        row = profiles_by_user.get(user.pk)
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


def _rest_timestamp(value):
    timestamp = parse_datetime(value)
    if timestamp is None:
        raise RuntimeError("Supabase returned an invalid timestamp.")
    return timestamp


def _rest_conversation_id(user_id, conversation_id):
    if conversation_id not in get_conversation_ids(user_id):
        raise Http404("Чат не найден.")
    return conversation_id


def _rest_post_id(value):
    if isinstance(value, str) and value.startswith("p"):
        value = value[1:]
    if not value:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError("Некорректная публикация.") from None


def _rest_post_model(row, users):
    post = Post(**row)
    post._state.adding = False
    author = users.get(post.author_id)
    if author is None:
        raise ImproperlyConfigured("A Supabase post author does not exist.")
    post._state.fields_cache["author"] = author
    return post


def _rest_chats(request):
    user_id = request.user.pk
    requested_username = request.GET.get("username")
    requested_conversation_id = None
    if requested_username:
        other_row = read_one(
            "auth_user",
            columns="id,username",
            filters=(("username", "eq", requested_username),),
        )
        if other_row is None:
            raise Http404("Пользователь не найден.")
        other_id = int(other_row["id"])
        if other_id != user_id:
            requested_conversation_id = get_direct_conversation_id(
                user_id,
                other_id,
            )
            if requested_conversation_id is None:
                requested_conversation_id = create_conversation(
                    [user_id, other_id]
                )["id"]

    conversation_ids = get_conversation_ids(user_id)
    if requested_conversation_id is not None:
        update_records(
            "chat_message",
            {"is_read": True},
            filters=(
                ("conversation_id", "eq", requested_conversation_id),
                ("author_id", "neq", user_id),
                ("is_read", "eq", False),
            ),
        )
    conversations = (
        read_all(
            "chat_conversation",
            filters=(("id", "in_", tuple(conversation_ids)),),
            order_by=(("updated_at", True), ("id", True)),
        )
        if conversation_ids
        else []
    )
    conversation_ids = [row["id"] for row in conversations]
    participants = (
        read_all(
            "chat_conversation_participants",
            filters=(("conversation_id", "in_", tuple(conversation_ids)),),
        )
        if conversation_ids
        else []
    )
    messages = (
        read_all(
            "chat_message",
            filters=(("conversation_id", "in_", tuple(conversation_ids)),),
            order_by=(("created_at", False), ("id", False)),
        )
        if conversation_ids
        else []
    )
    deleted_message_ids = {
        row["message_id"]
        for row in read_all(
            "chat_messagedeletion",
            columns="message_id",
            filters=(("user_id", "eq", user_id),),
        )
    }
    shared_post_ids = {
        row["shared_post_id"]
        for row in messages
        if row["shared_post_id"] is not None
    }
    shared_posts = (
        read_all(
            "posts_post",
            filters=(("id", "in_", tuple(shared_post_ids)),),
        )
        if shared_post_ids
        else []
    )
    user_ids = {row["user_id"] for row in participants}
    user_ids.update(row["author_id"] for row in shared_posts)
    user_map = _rest_users(user_ids)
    post_map = {
        row["id"]: _rest_post_model(row, user_map)
        for row in shared_posts
    }
    participants_by_conversation = {}
    for row in participants:
        participants_by_conversation.setdefault(row["conversation_id"], []).append(
            row["user_id"]
        )
    messages_by_conversation = {}
    for row in messages:
        if row["id"] in deleted_message_ids:
            continue
        messages_by_conversation.setdefault(row["conversation_id"], []).append(row)

    gradients = {
        1: "linear-gradient(135deg, #2D2926, #6C5A4B)",
        2: "linear-gradient(135deg, #B56E85, #6E3E5B)",
        3: "linear-gradient(135deg, #1D3557, #457B9D)",
        4: "linear-gradient(135deg, #C89666, #8C5B39)",
        5: "linear-gradient(135deg, #1B5E4B, #3C8D73)",
        6: "linear-gradient(135deg, #6B7280, #374151)",
    }
    dialogs = []
    for conversation in conversations:
        other_id = next(
            (
                participant_id
                for participant_id in participants_by_conversation.get(
                    conversation["id"], []
                )
                if participant_id != user_id
            ),
            None,
        )
        if other_id is None:
            continue
        other = user_map[other_id]
        profile = other.profile
        name = other.first_name or other.username
        message_payloads = []
        for message in messages_by_conversation.get(conversation["id"], []):
            created_at = _rest_timestamp(message["created_at"])
            shared_post = post_map.get(message["shared_post_id"])
            message_payloads.append(
                {
                    "id": f"m{message['id']}",
                    "from": "out" if message["author_id"] == user_id else "in",
                    "date": chat_date_label(created_at),
                    "time": created_at.strftime("%H:%M"),
                    "text": message["text"],
                    "read": message["is_read"],
                    "reactions": message["reactions"] or {},
                    "sharedPost": (
                        {
                            "id": f"p{shared_post.pk}",
                            "title": shared_post.title,
                            "snippet": shared_post.text[:120],
                            "badge": shared_post.get_post_type_display(),
                            "badgeCls": f"badge-{shared_post.post_type}",
                            "theme": f"theme-{shared_post.theme}",
                            "author": shared_post.author_display or f"@{shared_post.author.username}",
                            "font": shared_post.font,
                            "align": shared_post.align if shared_post.align in {"left", "center", "right"} else "left",
                            "fontSize": min(max(shared_post.font_size, 12), 36),
                            "titleAlign": shared_post.title_align if shared_post.title_align in {"left", "center", "right"} else "center",
                            "titleFontSize": min(max(shared_post.title_font_size, 14), 36),
                            "style": shared_post.editor_style,
                        }
                        if shared_post
                        else None
                    ),
                }
            )
        dialogs.append(
            {
                "id": str(conversation["id"]),
                "pinned": False,
                "muted": False,
                "unread": 0,
                "author": {
                    "name": name,
                    "username": other.username,
                    "initials": "".join(
                        part[0] for part in name.split()[:2]
                    ).upper(),
                    "avatarUrl": profile.avatar.url if profile.avatar else "",
                    "gradient": gradients.get(profile.avatar_color, gradients[1]),
                    "online": False,
                    "statusText": "не в сети",
                },
                "messages": message_payloads,
            }
        )

    now = timezone.now()
    now_iso = now.isoformat()
    own_notes = list_notes(
        author_id=user_id,
        active_after=now_iso,
        limit=1,
    )
    own_note = own_notes[0] if own_notes else None
    followed_ids = {
        row["following_id"] for row in get_follow_rows(follower_id=user_id)
    }
    active_notes = (
        read_all(
            "chat_note",
            filters=(
                ("expires_at", "gt", now_iso),
                ("author_id", "in_", tuple(followed_ids)),
            ),
            order_by=(("created_at", True),),
        )
        if followed_ids
        else []
    )
    note_user_map = _rest_users(
        [row["author_id"] for row in active_notes] + [user_id]
    )
    notes = []
    for note in active_notes:
        author = note_user_map[note["author_id"]]
        conversation_id = get_direct_conversation_id(user_id, author.pk)
        name = author.first_name or author.username
        notes.append(
            {
                "id": note["id"],
                "authorId": author.pk,
                "chatId": str(conversation_id) if conversation_id else "",
                "author": {
                    "name": name,
                    "username": author.username,
                    "initials": "".join(
                        part[0]
                        for part in (author.first_name or author.username).split()[:2]
                    ).upper(),
                    "avatarUrl": author.profile.avatar.url if author.profile.avatar else "",
                    "gradient": "linear-gradient(135deg, #B56E85, #6E3E5B)",
                    "online": False,
                },
                "text": note["text"],
                "postId": f"p{note['post_id']}" if note["post_id"] else None,
                "expiresAt": note["expires_at"],
            }
        )

    quick_post_rows = list_posts(limit=20)
    quick_users = _rest_users(
        [row["author_id"] for row in quick_post_rows]
    )
    quick_posts = [
        {
            "id": f"p{row['id']}",
            "url": f"misra.app/p/{row['id']}",
            "badge": _rest_post_model(row, quick_users).get_post_type_display(),
            "badgeCls": f"badge-{row['post_type']}",
            "theme": f"theme-{row['theme']}",
            "title": row["title"],
            "snippet": row["text"][:120],
            "author": f"@{quick_users[row['author_id']].username}",
        }
        for row in quick_post_rows
    ]
    own_posts = [
        {
            "id": f"p{post.pk}",
            "title": post.title,
            "snippet": post.text[:120],
            "badge": post.get_post_type_display(),
        }
        for post in list_all_user_posts(request.user)
    ][:50]
    own_profile = get_profile(request.user)
    own_note_post_id = own_note["post_id"] if own_note else None
    my_note = {
        "text": own_note["text"] if own_note else "",
        "avatarUrl": own_profile.avatar.url if own_profile.avatar else "",
        "link": f"misra.app/p/{own_note_post_id}" if own_note_post_id else "",
        "postId": f"p{own_note_post_id}" if own_note_post_id else None,
        "expiresAt": own_note["expires_at"] if own_note else None,
    }
    dump = lambda value: json.dumps(value, ensure_ascii=False).replace(
        "<", "\\u003C"
    ).replace(">", "\\u003E").replace("&", "\\u0026")
    return render(
        request,
        "posts/chats.html",
        {
            "active_nav": "chats",
            "db_dialogs_json": dump(dialogs),
            "db_notes_json": dump(notes),
            "db_quick_posts_json": dump(quick_posts),
            "db_own_posts_json": dump(own_posts),
            "db_my_note_json": dump(my_note),
        },
    )


@login_required
def chats(request):
    if settings.SUPABASE_REST_MODE:
        return _rest_chats(request)
    requested_username = request.GET.get("username")
    requested_conversation = None
    if requested_username:
        other = get_object_or_404(User, username=requested_username)
        conversation = None
        if other.pk != request.user.pk:
            for candidate in Conversation.objects.filter(participants=request.user).prefetch_related("participants"):
                participant_ids = set(candidate.participants.values_list("pk", flat=True))
                if participant_ids == {request.user.pk, other.pk}:
                    conversation = candidate
                    break
            if conversation is None:
                conversation = Conversation.objects.create()
                conversation.participants.add(request.user, other)
            requested_conversation = conversation
    if requested_conversation:
        requested_conversation.messages.filter(author__isnull=False).exclude(author=request.user).filter(is_read=False).update(is_read=True)
    conversation_messages = Message.objects.select_related(
        "author", "shared_post", "shared_post__author"
    ).order_by("created_at")
    conversations = (
        Conversation.objects.filter(participants=request.user)
        .prefetch_related(
            Prefetch("participants", queryset=User.objects.select_related("profile")),
            Prefetch("messages", queryset=conversation_messages),
        )
        .distinct()
    )
    dialogs = []
    for conversation in conversations:
        other = next(
            (participant for participant in conversation.participants.all() if participant.pk != request.user.pk),
            None,
        )
        if not other:
            continue
        messages = []
        for message in conversation.messages.all():
            messages.append(
                {
                    "id": f"m{message.pk}",
                    "from": "out" if message.author_id == request.user.pk else "in",
                    "date": message.created_at.strftime("%d.%m.%Y"),
                    "time": message.created_at.strftime("%H:%M"),
                    "text": message.text,
                    "read": message.is_read,
                    "date": chat_date_label(message.created_at),
                    "reactions": message.reactions or {},
                    "sharedPost": (
                        {
                            "id": f"p{message.shared_post_id}",
                            "title": message.shared_post.title,
                            "snippet": message.shared_post.text[:120],
                            "badge": message.shared_post.get_post_type_display(),
                            "badgeCls": f"badge-{message.shared_post.post_type}",
                            "theme": f"theme-{message.shared_post.theme}",
                            "author": message.shared_post.author_display or f"@{message.shared_post.author.username}",
                            "font": message.shared_post.font,
                            "align": message.shared_post.align if message.shared_post.align in {"left", "center", "right"} else "left",
                            "fontSize": min(max(message.shared_post.font_size, 12), 36),
                            "titleAlign": message.shared_post.title_align if message.shared_post.title_align in {"left", "center", "right"} else "center",
                            "titleFontSize": min(max(message.shared_post.title_font_size, 14), 36),
                            "style": message.shared_post.editor_style,
                        }
                        if message.shared_post_id else None
                    ),
                }
            )
        name = other.first_name or other.username
        profile = getattr(other, "profile", None)
        avatar_color = profile.avatar_color if profile else 1
        gradients = {
            1: "linear-gradient(135deg, #2D2926, #6C5A4B)",
            2: "linear-gradient(135deg, #B56E85, #6E3E5B)",
            3: "linear-gradient(135deg, #1D3557, #457B9D)",
            4: "linear-gradient(135deg, #C89666, #8C5B39)",
            5: "linear-gradient(135deg, #1B5E4B, #3C8D73)",
            6: "linear-gradient(135deg, #6B7280, #374151)",
        }
        dialogs.append(
            {
                "id": str(conversation.pk),
                "pinned": False,
                "muted": False,
                "unread": 0,
                "author": {
                    "name": name,
                    "username": other.username,
                    "initials": "".join(part[0] for part in name.split()[:2]).upper(),
                    "avatarUrl": profile.avatar.url if profile and profile.avatar else "",
                    "gradient": gradients.get(avatar_color, gradients[1]),
                    "online": False,
                    "statusText": "не в сети",
                },
                "messages": messages,
            }
        )
    dialogs_json = json.dumps(dialogs, ensure_ascii=False).replace("<", "\\u003C").replace(">", "\\u003E").replace("&", "\\u0026")
    now = timezone.now()
    own_note = Note.objects.filter(author=request.user, expires_at__gt=now).select_related("post").first()
    own_profile = getattr(request.user, "profile", None)
    notes = []
    followed_user_ids = request.user.following.values_list("following_id", flat=True)
    active_notes = (
        Note.objects.filter(
            expires_at__gt=now,
            author_id__in=followed_user_ids,
        )
        .exclude(author=request.user)
        .select_related("author", "author__profile", "post")
    )
    for note in active_notes:
        conversation = Conversation.objects.filter(participants=request.user).filter(participants=note.author).distinct().first()
        notes.append({
            "id": note.pk,
            "authorId": note.author_id,
            "chatId": str(conversation.pk) if conversation else "",
            "author": {
                "name": note.author.first_name or note.author.username,
                "username": note.author.username,
                "initials": "".join(part[0] for part in (note.author.first_name or note.author.username).split()[:2]).upper(),
                "avatarUrl": note.author.profile.avatar.url if getattr(note.author, "profile", None) and note.author.profile.avatar else "",
                "gradient": "linear-gradient(135deg, #B56E85, #6E3E5B)",
                "online": False,
            },
            "text": note.text,
            "postId": f"p{note.post_id}" if note.post_id else None,
            "expiresAt": note.expires_at.isoformat(),
        })
    quick_posts = [{
        "id": f"p{post.pk}",
        "url": f"misra.app/p/{post.pk}",
        "badge": post.get_post_type_display(),
        "badgeCls": f"badge-{post.post_type}",
        "theme": f"theme-{post.theme}",
        "title": post.title,
        "snippet": post.text[:120],
        "author": f"@{post.author.username}",
    } for post in Post.objects.select_related("author").all()[:20]]
    own_posts = [{
        "id": f"p{post.pk}",
        "title": post.title,
        "snippet": post.text[:120],
        "badge": post.get_post_type_display(),
    } for post in Post.objects.filter(author=request.user).order_by("-created_at")[:50]]
    notes_json = json.dumps(notes, ensure_ascii=False)
    quick_posts_json = json.dumps(quick_posts, ensure_ascii=False)
    own_posts_json = json.dumps(own_posts, ensure_ascii=False)
    my_note = {
        "text": own_note.text if own_note else "",
        "avatarUrl": own_profile.avatar.url if own_profile and own_profile.avatar else "",
        "link": f"misra.app/p/{own_note.post_id}" if own_note and own_note.post_id else "",
        "postId": f"p{own_note.post_id}" if own_note and own_note.post_id else None,
        "expiresAt": own_note.expires_at.isoformat() if own_note else None,
    }
    return render(
        request,
        "posts/chats.html",
        {
            "active_nav": "chats",
            "db_dialogs_json": dialogs_json,
            "db_notes_json": notes_json,
            "db_quick_posts_json": quick_posts_json,
            "db_own_posts_json": own_posts_json,
            "db_my_note_json": json.dumps(my_note, ensure_ascii=False),
        },
    )


@login_required
def note_list(request):
    if request.method != "GET":
        return JsonResponse({"ok": False, "error": "Method not allowed."}, status=405)
    now = timezone.now()
    if settings.SUPABASE_REST_MODE:
        now_iso = now.isoformat()
        own_rows = list_notes(
            author_id=request.user.pk,
            active_after=now_iso,
            limit=1,
        )
        own_note = own_rows[0] if own_rows else None
        followed_ids = {
            row["following_id"]
            for row in get_follow_rows(follower_id=request.user.pk)
        }
        note_rows = (
            read_all(
                "chat_note",
                filters=(
                    ("expires_at", "gt", now_iso),
                    ("author_id", "in_", tuple(followed_ids)),
                ),
                order_by=(("created_at", True),),
            )
            if followed_ids
            else []
        )
        users = _rest_users([row["author_id"] for row in note_rows])
        notes = [
            {
                "id": row["id"],
                "authorId": row["author_id"],
                "avatarUrl": (
                    users[row["author_id"]].profile.avatar.url
                    if users[row["author_id"]].profile.avatar
                    else ""
                ),
                "text": row["text"],
                "postId": row["post_id"],
                "expiresAt": row["expires_at"],
            }
            for row in note_rows
        ]
        return JsonResponse(
            {
                "ok": True,
                "own": {
                    "text": own_note["text"],
                    "postId": own_note["post_id"],
                    "expiresAt": own_note["expires_at"],
                }
                if own_note
                else None,
                "notes": notes,
            }
        )
    own_note = Note.objects.filter(author=request.user, expires_at__gt=now).select_related("post").first()
    notes = []
    followed_user_ids = request.user.following.values_list("following_id", flat=True)
    active_notes = (
        Note.objects.filter(
            expires_at__gt=now,
            author_id__in=followed_user_ids,
        )
        .exclude(author=request.user)
        .select_related("author", "author__profile", "post")
    )
    for note in active_notes:
        notes.append({
            "id": note.pk,
            "authorId": note.author_id,
            "avatarUrl": note.author.profile.avatar.url if getattr(note.author, "profile", None) and note.author.profile.avatar else "",
            "text": note.text,
            "postId": note.post_id,
            "expiresAt": note.expires_at.isoformat(),
        })
    return JsonResponse({
        "ok": True,
        "own": {
            "text": own_note.text if own_note else "",
            "postId": own_note.post_id if own_note else None,
            "expiresAt": own_note.expires_at.isoformat() if own_note else None,
        } if own_note else None,
        "notes": notes,
    })


@login_required
@require_POST
def note_save(request):
    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        data = request.POST
    text = str(data.get("text", "")).strip()
    if not text:
        return JsonResponse({"ok": False, "error": "Введите текст заметки."}, status=400)
    if len(text) > 120:
        return JsonResponse({"ok": False, "error": "Максимум 120 символов."}, status=400)
    post_id = data.get("post_id")
    if settings.SUPABASE_REST_MODE:
        try:
            post_id = _rest_post_id(post_id)
        except ValueError as error:
            return JsonResponse({"ok": False, "error": str(error)}, status=400)
        if post_id and get_post_model(post_id) is None:
            raise Http404("Публикация не найдена.")
        now = timezone.now()
        current_notes = list_notes(
            author_id=request.user.pk,
            active_after=now.isoformat(),
            limit=1,
        )
        row = save_note(
            note_id=current_notes[0]["id"] if current_notes else None,
            author_id=request.user.pk,
            text=text,
            post_id=post_id,
            expires_at=(now + timedelta(hours=24)).isoformat(),
        )
        return JsonResponse(
            {
                "ok": True,
                "id": row["id"],
                "text": row["text"],
                "postId": row["post_id"],
                "expiresAt": row["expires_at"],
            }
        )
    if isinstance(post_id, str) and post_id.startswith("p"):
        post_id = post_id[1:]
    post = None
    if post_id:
        post = get_object_or_404(Post, pk=post_id)
    note = Note.objects.filter(author=request.user, expires_at__gt=timezone.now()).order_by("-created_at").first()
    if note:
        note.text = text
        note.post = post
        note.expires_at = timezone.now() + timedelta(hours=24)
        note.save(update_fields=["text", "post", "expires_at"])
    else:
        note = Note.objects.create(author=request.user, text=text, post=post)
    return JsonResponse({
        "ok": True,
        "id": note.pk,
        "text": note.text,
        "postId": note.post_id,
        "expiresAt": note.expires_at.isoformat(),
    })


@login_required
@require_http_methods(["DELETE"])
def note_delete(request):
    if settings.SUPABASE_REST_MODE:
        now_iso = timezone.now().isoformat()
        current_notes = list_notes(
            author_id=request.user.pk,
            active_after=now_iso,
            limit=1,
        )
        if not current_notes:
            return JsonResponse(
                {"ok": False, "error": "Заметка не найдена."},
                status=404,
            )
        delete_records(
            "chat_note",
            filters=(
                ("id", "eq", current_notes[0]["id"]),
                ("author_id", "eq", request.user.pk),
            ),
        )
        return JsonResponse({"ok": True})
    note = Note.objects.filter(author=request.user, expires_at__gt=timezone.now()).order_by("-created_at").first()
    if not note:
        return JsonResponse({"ok": False, "error": "Заметка не найдена."}, status=404)
    note.delete()
    return JsonResponse({"ok": True})


@login_required
@require_POST
def note_reply(request, note_id):
    if settings.SUPABASE_REST_MODE:
        note = read_one(
            "chat_note",
            filters=(
                ("id", "eq", note_id),
                ("expires_at", "gt", timezone.now().isoformat()),
            ),
        )
        if note is None:
            raise Http404("Заметка не найдена.")
        if note["author_id"] == request.user.pk:
            return JsonResponse({"ok": False, "error": "Нельзя ответить на свою заметку."}, status=400)
        try:
            data = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            data = request.POST
        reply_text = str(data.get("text", "")).strip()
        if not reply_text:
            return JsonResponse({"ok": False, "error": "Введите ответ."}, status=400)
        conversation_id = get_direct_conversation_id(
            request.user.pk,
            note["author_id"],
        )
        if conversation_id is None:
            conversation_id = create_conversation(
                [request.user.pk, note["author_id"]]
            )["id"]
        message = create_message(
            conversation_id=conversation_id,
            author_id=request.user.pk,
            text=f"Ответ на заметку «{note['text']}»: {reply_text}",
            shared_post_id=note["post_id"],
        )
        update_records(
            "chat_conversation",
            {"updated_at": timezone.now().isoformat()},
            filters=(("id", "eq", conversation_id),),
        )
        return JsonResponse(
            {
                "ok": True,
                "conversationId": conversation_id,
                "messageId": message["id"],
            }
        )
    note = get_object_or_404(Note.objects.select_related("author", "post"), pk=note_id, expires_at__gt=timezone.now())
    if note.author_id == request.user.pk:
        return JsonResponse({"ok": False, "error": "Нельзя ответить на свою заметку."}, status=400)
    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        data = request.POST
    reply_text = str(data.get("text", "")).strip()
    if not reply_text:
        return JsonResponse({"ok": False, "error": "Введите ответ."}, status=400)
    conversation = None
    for candidate in Conversation.objects.filter(participants=request.user).filter(participants=note.author).distinct():
        if set(candidate.participants.values_list("pk", flat=True)) == {request.user.pk, note.author_id}:
            conversation = candidate
            break
    if conversation is None:
        conversation = Conversation.objects.create()
        conversation.participants.add(request.user, note.author)
    message = Message.objects.create(
        conversation=conversation,
        author=request.user,
        text=f"Ответ на заметку «{note.text}»: {reply_text}",
        shared_post=note.post,
    )
    conversation.save(update_fields=["updated_at"])
    return JsonResponse({"ok": True, "conversationId": conversation.pk, "messageId": message.pk})


@login_required
@require_POST
def send_message(request, conversation_id):
    if settings.SUPABASE_REST_MODE:
        _rest_conversation_id(request.user.pk, conversation_id)
        text = request.POST.get("text", "").strip()
        try:
            post_id = _rest_post_id(request.POST.get("post_id"))
        except ValueError as error:
            return JsonResponse({"ok": False, "error": str(error)}, status=400)
        if post_id:
            post = get_post_model(post_id)
            if post is None or post.author_id != request.user.pk:
                raise Http404("Публикация не найдена.")
        else:
            post = None
        if not text and post is None:
            return JsonResponse({"ok": False, "error": "Введите сообщение или выберите публикацию."}, status=400)
        message = create_message(
            conversation_id=conversation_id,
            author_id=request.user.pk,
            text=text,
            shared_post_id=post.pk if post else None,
        )
        update_records(
            "chat_conversation",
            {"updated_at": timezone.now().isoformat()},
            filters=(("id", "eq", conversation_id),),
        )
        created_at = _rest_timestamp(message["created_at"])
        return JsonResponse(
            {
                "ok": True,
                "id": message["id"],
                "time": created_at.strftime("%H:%M"),
            }
        )
    conversation = get_object_or_404(
        Conversation.objects.filter(participants=request.user),
        pk=conversation_id,
    )
    text = request.POST.get("text", "").strip()
    post_id = request.POST.get("post_id")
    if post_id and str(post_id).startswith("p"):
        post_id = post_id[1:]
    shared_post = None
    if post_id:
        shared_post = get_object_or_404(Post, pk=post_id, author=request.user)
    if not text and not shared_post:
        return JsonResponse({"ok": False, "error": "Введите сообщение или выберите публикацию."}, status=400)
    message = Message.objects.create(
        conversation=conversation,
        author=request.user,
        text=text,
        shared_post=shared_post,
    )
    conversation.save(update_fields=["updated_at"])
    return JsonResponse(
        {
            "ok": True,
            "id": message.pk,
            "time": message.created_at.strftime("%H:%M"),
        }
    )


@login_required
@require_POST
def open_conversation(request, conversation_id):
    if settings.SUPABASE_REST_MODE:
        _rest_conversation_id(request.user.pk, conversation_id)
        update_records(
            "chat_message",
            {"is_read": True},
            filters=(
                ("conversation_id", "eq", conversation_id),
                ("author_id", "neq", request.user.pk),
                ("is_read", "eq", False),
            ),
        )
        return JsonResponse({"ok": True})
    conversation = get_object_or_404(
        Conversation.objects.filter(participants=request.user),
        pk=conversation_id,
    )
    conversation.messages.exclude(author=request.user).filter(is_read=False).update(is_read=True)
    return JsonResponse({"ok": True})
