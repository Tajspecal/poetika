from django.db import models
from django.conf import settings


class Profile(models.Model):
    AVATAR_COLORS = [(number, f"Цвет {number}") for number in range(1, 7)]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    bio = models.TextField("О себе", blank=True, max_length=500)
    avatar = models.ImageField("Аватар", upload_to="avatars/", blank=True)
    avatar_color = models.PositiveSmallIntegerField(
        "Цвет аватара",
        choices=AVATAR_COLORS,
        default=1,
    )

    def __str__(self):
        return f"Профиль {self.user.username}"


class Follow(models.Model):
    follower = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="following",
    )
    following = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="followers",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("follower", "following"),
                name="unique_account_follow",
            ),
            models.CheckConstraint(
                condition=~models.Q(follower=models.F("following")),
                name="prevent_self_follow",
            ),
        ]
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.follower} → {self.following}"
