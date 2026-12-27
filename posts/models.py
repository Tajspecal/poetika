import re

from django.conf import settings
from django.db import models


BACKGROUND_CHOICES = (
    ("parchment", "Пергамент"),
    ("minimal", "Минимал"),
    ("ivory", "Слоновая кость"),
    ("linen", "Лён"),
    ("paper", "Бумага"),
    ("sand", "Песок"),
    ("night", "Ночь"),
    ("emerald", "Изумруд"),
    ("graphite", "Графит"),
    ("bordeaux", "Бордо"),
    ("espresso", "Эспрессо"),
    ("abyss", "Глубина"),
    ("sakura", "Сакура"),
    ("mint", "Мята"),
    ("lavender", "Лаванда"),
    ("sky", "Небо"),
    ("peach", "Персик"),
    ("sage", "Шалфей"),
    ("sunset", "Закат"),
    ("dawn", "Рассвет"),
    ("twilight", "Сумерки"),
    ("amber", "Янтарь"),
    ("aurora", "Аврора"),
    ("plum", "Слива"),
)

FONT_CHOICES = (
    ("cormorant", "Cormorant Garamond"),
    ("playfair", "Playfair Display"),
    ("lora", "Lora"),
    ("robotoslab", "Roboto Slab"),
    ("merri", "Merriweather"),
    ("ptserif", "PT Serif"),
    ("ebgaramond", "EB Garamond"),
    ("marck", "Marck Script"),
    ("badscript", "Bad Script"),
    ("caveat", "Caveat"),
    ("neucha", "Neucha"),
    ("pacifico", "Pacifico"),
    ("comfortaa", "Comfortaa"),
    ("montserrat", "Montserrat"),
    ("poiret", "Poiret One"),
    ("kelly", "Kelly Slab"),
    ("lobster", "Lobster"),
    ("amatic", "Amatic SC"),
    ("ruslan", "Ruslan Display"),
    ("yeseva", "Yeseva One"),
)

ALIGN_CHOICES = (
    ("left", "Слева"),
    ("center", "По центру"),
    ("right", "Справа"),
)

FRAME_CHOICES = (
    ("none", "Без рамки"),
    ("thin", "Тонкая"),
    ("double", "Двойная"),
    ("dashed", "Пунктир"),
    ("corners", "Уголки"),
    ("classic", "Классическая"),
    ("gold", "Золотая"),
    ("passepartout", "Паспарту"),
    ("vintage", "Винтажная"),
    ("shadow", "Тень"),
    ("rounded", "Скруглённая"),
    ("dotted", "Точечная"),
)

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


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
    author_display = models.CharField("Автор на карточке", max_length=80, blank=True)
    text = models.TextField("Текст")
    transliterations = models.JSONField(default=dict, blank=True)
    post_type = models.CharField(
        "Формат",
        max_length=10,
        choices=PostType.choices,
        default=PostType.POEM,
        db_index=True,
    )
    source = models.CharField("Источник", max_length=100, blank=True)
    tags = models.CharField("Хештеги", max_length=200, blank=True)
    theme = models.CharField(max_length=20, default="parchment")
    font = models.CharField(max_length=20, default="cormorant")
    align = models.CharField(max_length=10, default="left")
    font_size = models.PositiveSmallIntegerField(default=19)
    title_align = models.CharField(max_length=10, default="center")
    title_font_size = models.PositiveSmallIntegerField(default=23)
    author_align = models.CharField(max_length=10, default="right")
    author_font_size = models.PositiveSmallIntegerField(default=14)
    custom_background = models.JSONField("Пользовательский фон", blank=True, null=True)
    frame = models.CharField(
        "Рамка",
        max_length=20,
        choices=FRAME_CHOICES,
        default="none",
    )
    frame_color = models.CharField("Цвет рамки", max_length=7, default="#1C1F24")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return self.title or self.text[:40]

    @property
    def editor_style(self):
        styles = [f"--fc:{self.safe_frame_color}"]
        background = self.custom_background
        if isinstance(background, dict):
            mode = background.get("mode")
            color = background.get("c1")
            text_color = background.get("textColor")
            color2 = background.get("c2")
            angle = background.get("angle")
            valid = (
                mode in {"solid", "gradient"}
                and isinstance(color, str)
                and _HEX_COLOR_RE.fullmatch(color)
                and isinstance(text_color, str)
                and _HEX_COLOR_RE.fullmatch(text_color)
            )
            if mode == "gradient":
                valid = (
                    valid
                    and isinstance(color2, str)
                    and _HEX_COLOR_RE.fullmatch(color2)
                    and isinstance(angle, int)
                    and not isinstance(angle, bool)
                    and 0 <= angle <= 360
                )
            if valid:
                bg_value = (
                    f"linear-gradient({angle}deg, {color}, {color2})"
                    if mode == "gradient"
                    else color
                )
                styles.extend((f"background:{bg_value}", f"color:{text_color}"))
        return ";".join(styles)

    @property
    def safe_frame_color(self):
        if isinstance(self.frame_color, str) and _HEX_COLOR_RE.fullmatch(self.frame_color):
            return self.frame_color
        return "#1C1F24"

    @property
    def tag_list(self):
        return self.tags.split()
