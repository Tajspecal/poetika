import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Prefetch
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_POST, require_http_methods

from accounts.decorators import login_required
from accounts.models import Profile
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


@login_required
def chats(request):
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
<<<<<<< HEAD
                    "avatarUrl": profile.avatar.url if profile and profile.avatar else "",
=======
>>>>>>> cad0c3067fdd322eda36d336325bf81124f43a50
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
<<<<<<< HEAD
    own_profile = getattr(request.user, "profile", None)
=======
>>>>>>> cad0c3067fdd322eda36d336325bf81124f43a50
    notes = []
    followed_user_ids = request.user.following.values_list("following_id", flat=True)
    active_notes = (
        Note.objects.filter(
            expires_at__gt=now,
            author_id__in=followed_user_ids,
        )
        .exclude(author=request.user)
<<<<<<< HEAD
        .select_related("author", "author__profile", "post")
=======
        .select_related("author", "post")
>>>>>>> cad0c3067fdd322eda36d336325bf81124f43a50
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
<<<<<<< HEAD
                "avatarUrl": note.author.profile.avatar.url if getattr(note.author, "profile", None) and note.author.profile.avatar else "",
=======
>>>>>>> cad0c3067fdd322eda36d336325bf81124f43a50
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
<<<<<<< HEAD
        "avatarUrl": own_profile.avatar.url if own_profile and own_profile.avatar else "",
=======
>>>>>>> cad0c3067fdd322eda36d336325bf81124f43a50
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
    own_note = Note.objects.filter(author=request.user, expires_at__gt=now).select_related("post").first()
    notes = []
    followed_user_ids = request.user.following.values_list("following_id", flat=True)
    active_notes = (
        Note.objects.filter(
            expires_at__gt=now,
            author_id__in=followed_user_ids,
        )
        .exclude(author=request.user)
<<<<<<< HEAD
        .select_related("author", "author__profile", "post")
=======
        .select_related("author", "post")
>>>>>>> cad0c3067fdd322eda36d336325bf81124f43a50
    )
    for note in active_notes:
        notes.append({
            "id": note.pk,
            "authorId": note.author_id,
<<<<<<< HEAD
            "avatarUrl": note.author.profile.avatar.url if getattr(note.author, "profile", None) and note.author.profile.avatar else "",
=======
>>>>>>> cad0c3067fdd322eda36d336325bf81124f43a50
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
    note = Note.objects.filter(author=request.user, expires_at__gt=timezone.now()).order_by("-created_at").first()
    if not note:
        return JsonResponse({"ok": False, "error": "Заметка не найдена."}, status=404)
    note.delete()
    return JsonResponse({"ok": True})


@login_required
@require_POST
def note_reply(request, note_id):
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
    conversation = get_object_or_404(
        Conversation.objects.filter(participants=request.user),
        pk=conversation_id,
    )
    conversation.messages.exclude(author=request.user).filter(is_read=False).update(is_read=True)
    return JsonResponse({"ok": True})
