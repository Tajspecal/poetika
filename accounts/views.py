from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout, update_session_auth_hash
from django.urls import reverse

from .decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.views import LoginView
from django.db import transaction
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
            return redirect("accounts:my-profile")
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})


@login_required
def my_profile(request):
    return profile_detail(request, request.user)


@login_required
def settings_view(request):
    return render(request, "accounts/settings.html", {"active_nav": "profile"})


def public_profile(request, username):
    user = get_object_or_404(User, username=username)
    return profile_detail(request, user)


def profile_detail(request, user):
    profile, _ = Profile.objects.get_or_create(user=user)
    is_own_profile = request.user.is_authenticated and request.user.pk == user.pk
    is_following = (
        request.user.is_authenticated
        and Follow.objects.filter(follower=request.user, following=user).exists()
    )
    posts = user.posts.all()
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
            profile = form.save(commit=False)
            if request.POST.get("avatar-clear") and not request.FILES.get("avatar"):
                if profile.avatar:
                    profile.avatar.delete(save=False)
                profile.avatar = ""
            profile.save()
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
            "password_form": PasswordChangeForm(request.user),
            "delete_form": AccountDeleteForm(request.user),
            "profile": profile,
            "avatar_colors": Profile.AVATAR_COLORS,
            "active_nav": "profile",
            "clear_avatar": bool(request.POST.get("avatar-clear")),
        },
    )


@login_required
def change_password(request):
    if request.method != "POST":
        return redirect("accounts:edit-profile")

    form = PasswordChangeForm(request.user, request.POST)
    for field in form.fields.values():
        field.widget.attrs["class"] = "input input--password"
    if form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Пароль изменён.")
        return redirect("accounts:edit-profile")
    profile, _ = Profile.objects.get_or_create(user=request.user)
    profile_form = ProfileForm(instance=profile)
    delete_form = AccountDeleteForm(request.user)
    return render(
        request,
        "accounts/edit_profile.html",
        {
            "form": profile_form,
            "password_form": form,
            "delete_form": delete_form,
            "profile": profile,
            "avatar_colors": Profile.AVATAR_COLORS,
            "active_nav": "profile",
            "open_password_form": True,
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
    profile, _ = Profile.objects.get_or_create(user=request.user)
    return render(
        request,
        "accounts/edit_profile.html",
        {
            "form": ProfileForm(instance=profile),
            "delete_form": form,
            "open_delete_modal": True,
            "profile": profile,
            "password_form": PasswordChangeForm(request.user),
            "avatar_colors": Profile.AVATAR_COLORS,
            "active_nav": "profile",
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


def connections(request, username, kind):
    user = get_object_or_404(User, username=username)
    if kind == "followers":
        edges = Follow.objects.filter(following=user).select_related("follower")
        people = [edge.follower for edge in edges]
        title = "Подписчики"
    elif kind == "following":
        edges = Follow.objects.filter(follower=user).select_related("following")
        people = [edge.following for edge in edges]
        title = "Подписки"
    else:
        return redirect("accounts:public-profile", username=username)

    return render(
        request,
        "accounts/connections.html",
        {
            "people": people,
            "title": title,
            "profile_user": user,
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
