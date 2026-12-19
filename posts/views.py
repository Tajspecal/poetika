from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import login_required
from accounts.models import Profile

from .forms import PostForm
from .models import Post


def post_detail(request, pk):
    post = get_object_or_404(
        Post.objects.select_related("author"),
        pk=pk,
    )
    author_profile = Profile.objects.filter(user=post.author).first()
    is_own_profile = (
        request.user.is_authenticated and request.user.pk == post.author_id
    )
    return render(
        request,
        "posts/detail.html",
        {
            "post": post,
            "author_profile": author_profile,
            "display_name": post.author.first_name or post.author.username,
            "is_own_profile": is_own_profile,
            "active_nav": "profile",
        },
    )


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
