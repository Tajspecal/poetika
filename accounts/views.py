from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout, update_session_auth_hash
from django.urls import reverse

from .decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import AccountDeleteForm, LoginForm, ProfileForm, RegistrationForm
from .models import Follow, Profile

User = get_user_model()


class AccountLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def dispatch(self, request, *args, **kwargs):
        if "next" in request.GET:
            return redirect("accounts:login")
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        return reverse("accounts:my-profile")

    def form_valid(self, form):
        response = super().form_valid(form)
        if not form.cleaned_data.get("remember"):
            self.request.session.set_expiry(0)
        profile, _ = Profile.objects.get_or_create(user=form.get_user())
        self.request.session["interface_language"] = profile.language
        return response


def register(request):
    if request.user.is_authenticated:
        return redirect("accounts:my-profile")

    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                user = form.save()
                Profile.objects.create(user=user)
            messages.success(request, "Аккаунт создан. Добро пожаловать!")
            login(request, user)
            request.session["interface_language"] = "ru"
            return redirect("accounts:my-profile")
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})


@login_required
def my_profile(request):
    return profile_detail(request, request.user)


@login_required
def settings_view(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    request.session["interface_language"] = profile.language
    request.session.modified = True
    return render(
        request,
        "accounts/settings.html",
        {
            "active_nav": "profile",
            "password_form": PasswordChangeForm(request.user),
            "delete_form": AccountDeleteForm(request.user),
            "interface_language": request.session.get("interface_language", profile.language),
            "language_choices": Profile.LANGUAGE_CHOICES,
        },
    )


@login_required
@require_POST
def set_language(request):
    language = request.POST.get("language")
    valid_languages = {code for code, _label in Profile.LANGUAGE_CHOICES}
    if language not in valid_languages:
        return redirect("accounts:settings")

    profile, _ = Profile.objects.get_or_create(user=request.user)
    profile.language = language
    profile.save(update_fields=["language"])
    request.session["interface_language"] = language
    messages.success(request, "Язык интерфейса изменён.")
    return redirect("accounts:settings")


def public_profile(request, username):
    user = get_object_or_404(User, username=username)
    return profile_detail(request, user)


def profile_detail(request, user):
    profile, _ = Profile.objects.get_or_create(user=user)
    is_own_profile = request.user.is_authenticated and request.user.pk == user.pk
    if is_own_profile:
        request.session["interface_language"] = profile.language
    is_following = (
        request.user.is_authenticated
        and Follow.objects.filter(follower=request.user, following=user).exists()
    )
    posts = (
        user.posts.select_related("author")
        .prefetch_related("comments", "likes", "bookmarks")
        .annotate(
            likes_count=Count("likes", distinct=True),
            comments_count=Count("comments", distinct=True),
        )
        .order_by("-created_at", "-pk")
    )
    return render(
        request,
        "accounts/profile.html",
        {
            "profile": profile,
            "is_own_profile": is_own_profile,
            "is_following": is_following,
            "display_name": user.first_name or user.username,
            "posts": posts,
            "posts_count": posts.count(),
            "followers_count": user.followers.count(),
            "following_count": user.following.count(),
            "active_nav": "profile",
        },
    )


@login_required
def edit_profile(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        form = ProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            old_avatar_name = profile.avatar.name if profile.avatar else ""
            profile = form.save(commit=False)
            if request.POST.get("avatar-clear") and not request.FILES.get("avatar"):
                profile.avatar = ""
            profile.save()
            if old_avatar_name and profile.avatar.name != old_avatar_name:
                profile.avatar.storage.delete(old_avatar_name)
            profile.user.save(update_fields=["first_name"])
            messages.success(request, "Профиль обновлён.")
            return redirect("accounts:my-profile")
    else:
        form = ProfileForm(instance=profile)

    return render(
        request,
        "accounts/edit_profile.html",
        {
            "form": form,
            "profile": profile,
            "avatar_colors": Profile.AVATAR_COLORS,
            "active_nav": "profile",
            "clear_avatar": bool(request.POST.get("avatar-clear")),
        },
    )


@login_required
def change_password(request):
    if request.method != "POST":
        return redirect("accounts:settings")

    form = PasswordChangeForm(request.user, request.POST)
    for field in form.fields.values():
        field.widget.attrs["class"] = "input input--password"
    if form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Пароль изменён.")
        return redirect("accounts:edit-profile")
    return render(
        request,
        "accounts/settings.html",
        {
            "password_form": form,
            "delete_form": AccountDeleteForm(request.user),
            "active_nav": "profile",
            "open_password_form": True,
            "interface_language": request.session.get("interface_language", "ru"),
            "language_choices": Profile.LANGUAGE_CHOICES,
        },
        status=400,
    )


@login_required
@require_POST
def delete_account(request):
    form = AccountDeleteForm(request.user, request.POST)
    if form.is_valid():
        user = request.user
        logout(request)
        user.delete()
        messages.success(request, "Аккаунт удалён.")
        return redirect("accounts:login")
    return render(
        request,
        "accounts/settings.html",
        {
            "delete_form": form,
            "open_delete_modal": True,
            "password_form": PasswordChangeForm(request.user),
            "active_nav": "profile",
            "interface_language": request.session.get("interface_language", "ru"),
            "language_choices": Profile.LANGUAGE_CHOICES,
        },
        status=400,
    )


@login_required
@require_POST
def toggle_follow(request, username):
    target = get_object_or_404(User, username=username)
    if target.pk == request.user.pk:
        messages.error(request, "Нельзя подписаться на собственный профиль.")
        return redirect("accounts:public-profile", username=username)

    follow, created = Follow.objects.get_or_create(
        follower=request.user,
        following=target,
    )
    if not created:
        follow.delete()
    return redirect("accounts:public-profile", username=username)


@login_required
@require_POST
def toggle_follow_json(request, username):
    target = get_object_or_404(User, username=username)
    if target.pk == request.user.pk:
        return JsonResponse({"ok": False, "error": "Нельзя подписаться на собственный профиль."}, status=400)

    follow_qs = Follow.objects.filter(follower=request.user, following=target)
    if follow_qs.exists():
        follow_qs.delete()
        is_following = False
    else:
        Follow.objects.create(follower=request.user, following=target)
        is_following = True
    return JsonResponse({
        "ok": True,
        "is_following": is_following,
        "followers_count": target.followers.count(),
    })


@login_required
@require_POST
def remove_follower(request, username, follower_username):
    profile_user = get_object_or_404(User, username=username)
    follower = get_object_or_404(User, username=follower_username)
    if profile_user.pk != request.user.pk:
        return JsonResponse({"ok": False, "error": "Недостаточно прав."}, status=403)

    Follow.objects.filter(follower=follower, following=profile_user).delete()
    return JsonResponse({"ok": True})


def connections(request, username, kind):
    user = get_object_or_404(User, username=username)
    if kind not in {"followers", "following"}:
        return redirect("accounts:public-profile", username=username)

    viewer = request.user if request.user.is_authenticated else None
    is_own_profile = bool(viewer and viewer.pk == user.pk)

    def items(edges, person_attr):
        people = []
        for edge in edges:
            person = getattr(edge, person_attr)
            is_following = bool(viewer and viewer.pk != person.pk and Follow.objects.filter(follower=viewer, following=person).exists())
            people.append({"user": person, "is_following": is_following})
        return people

    followers = items(
        Follow.objects.filter(following=user).select_related("follower", "follower__profile"),
        "follower",
    )
    following = items(
        Follow.objects.filter(follower=user).select_related("following", "following__profile"),
        "following",
    )

    for person in following:
        if is_own_profile:
            person["is_following"] = True

    return render(
        request,
        "accounts/connections.html",
        {
            "profile_user": user,
            "followers": followers,
            "following": following,
            "followers_count": len(followers),
            "following_count": len(following),
            "is_own_profile": is_own_profile,
            "initial_tab": kind,
            "active_nav": "profile",
        },
    )


@login_required
def section(request, section_name):
    if section_name == "create":
        return redirect("posts:create")

    titles = {
        "feed": "Лента",
        "search": "Поиск",
        "chats": "Чаты",
    }
    title = titles.get(section_name)
    if title is None:
        if section_name == "create":
            return redirect("posts:create")
        return redirect("accounts:my-profile")
    return render(
        request,
        "accounts/stub.html",
        {"title": title, "active_nav": section_name},
    )


@login_required
@require_POST
def logout_view(request):
    logout(request)
    return redirect("accounts:login")
