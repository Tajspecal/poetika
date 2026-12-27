from django.db import models
from django.conf import settings

from posts.models import Post


class PostLike(models.Model):
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="likes",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_likes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("post", "user"),
                name="unique_post_like",
            )
        ]

    def __str__(self):
        return f"{self.user_id} likes {self.post_id}"


class Comment(models.Model):
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_comments",
    )
    text = models.TextField()
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        related_name="replies",
        null=True,
        blank=True,
    )
    likes_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at",)


class CommentLike(models.Model):
    comment = models.ForeignKey(
        Comment,
        on_delete=models.CASCADE,
        related_name="comment_likes",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="comment_likes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("comment", "user"),
                name="unique_comment_like",
            )
        ]


class PostBookmark(models.Model):
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="bookmarks",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_bookmarks",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("post", "user"),
                name="unique_post_bookmark",
            )
        ]


class PostShare(models.Model):
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="shares",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_shares",
    )
    created_at = models.DateTimeField(auto_now_add=True)


class PostReport(models.Model):
    class Reason(models.TextChoices):
        SPAM = "spam", "Спам"
        HARASSMENT = "harassment", "Оскорбления или травля"
        INAPPROPRIATE = "inappropriate", "Неприемлемый контент"
        COPYRIGHT = "copyright", "Нарушение авторских прав"
        OTHER = "other", "Другое"

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="reports",
        verbose_name="Публикация",
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_reports",
        verbose_name="Автор жалобы",
    )
    reason = models.CharField("Причина", max_length=20, choices=Reason.choices)
    details = models.TextField("Комментарий", blank=True)
    created_at = models.DateTimeField("Дата жалобы", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("post", "reporter"),
                name="unique_post_reporter",
            )
        ]

    def __str__(self):
        return f"{self.get_reason_display()} — публикация {self.post_id}"
