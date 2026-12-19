from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import LoginForm, ProfileForm, RegistrationForm
from .models import Follow, Profile

User = get_user_model()


class AccountLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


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
    return render(
        request,
        "accounts/profile.html",
        {
            "profile": profile,
            "is_own_profile": is_own_profile,
            "is_following": is_following,
            "followers_count": user.followers.count(),
            "following_count": user.following.count(),
        },
    )


@login_required
def edit_profile(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        form = ProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Профиль обновлён.")
            return redirect("accounts:my-profile")
    else:
        form = ProfileForm(instance=profile)

    return render(request, "accounts/edit_profile.html", {"form": form})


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
        {"people": people, "title": title, "profile_user": user},
    )


@login_required
@require_POST
def logout_view(request):
    logout(request)
    return redirect("accounts:login")
