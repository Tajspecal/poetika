from django.conf import settings
from django.db import models


class Post(models.Model):
    class PostType(models.TextChoices):
        POEM = "poem", "Стих"
        SONG = "song", "Песня"
        QUOTE = "quote", "Цитата"
        PROSE = "prose", "Проза"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posts",
    )
    title = models.CharField("Заголовок", max_length=60, blank=True)
    text = models.TextField("Текст")
    post_type = models.CharField(
        "Формат",
        max_length=10,
        choices=PostType.choices,
        default=PostType.POEM,
    )
    source = models.CharField("Источник", max_length=100, blank=True)
    tags = models.CharField("Хештеги", max_length=200, blank=True)
    theme = models.CharField(max_length=20, default="parchment")
    font = models.CharField(max_length=20, default="cormorant")
    align = models.CharField(max_length=10, default="left")
    font_size = models.PositiveSmallIntegerField(default=19)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return self.title or self.text[:40]

    @property
    def tag_list(self):
        return self.tags.split()
