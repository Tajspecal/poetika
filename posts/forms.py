import re

from django import forms
from django.conf import settings
from django.utils import timezone

from config.supabase import create_post, post_model_from_row, update_post

from .models import (
    ALIGN_CHOICES,
    BACKGROUND_CHOICES,
    FONT_CHOICES,
    FRAME_CHOICES,
    Post,
)

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class PostForm(forms.ModelForm):
    author_display = forms.CharField(
        max_length=80,
        required=False,
        strip=True,
        widget=forms.TextInput(
            attrs={
                "class": "editor-author-input",
                "placeholder": "Автор",
                "maxlength": 80,
                "autocomplete": "off",
            }
        ),
    )
    theme = forms.ChoiceField(choices=BACKGROUND_CHOICES, widget=forms.HiddenInput())
    font = forms.ChoiceField(choices=FONT_CHOICES, widget=forms.HiddenInput())
    align = forms.ChoiceField(choices=ALIGN_CHOICES, widget=forms.HiddenInput())
    title_align = forms.ChoiceField(
        choices=ALIGN_CHOICES,
        initial="center",
        widget=forms.HiddenInput(),
    )
    author_align = forms.ChoiceField(
        choices=ALIGN_CHOICES,
        initial="right",
        widget=forms.HiddenInput(),
    )
    font_size = forms.IntegerField(
        min_value=14,
        max_value=28,
        initial=19,
        widget=forms.HiddenInput(),
    )
    title_font_size = forms.IntegerField(
        min_value=14,
        max_value=28,
        initial=23,
        widget=forms.HiddenInput(),
    )
    author_font_size = forms.IntegerField(
        min_value=14,
        max_value=28,
        initial=14,
        widget=forms.HiddenInput(),
    )
    custom_background = forms.JSONField(
        required=False,
        widget=forms.HiddenInput(),
    )
    frame = forms.ChoiceField(
        choices=FRAME_CHOICES,
        required=False,
        initial="none",
        widget=forms.HiddenInput(),
    )
    frame_color = forms.CharField(
        max_length=7,
        required=False,
        initial="#1C1F24",
        widget=forms.HiddenInput(),
    )

    class Meta:
        model = Post
        fields = (
            "post_type",
            "title",
            "author_display",
            "text",
            "source",
            "tags",
            "theme",
            "font",
            "align",
            "title_align",
            "author_align",
            "font_size",
            "title_font_size",
            "author_font_size",
            "custom_background",
            "frame",
            "frame_color",
        )
        labels = {
            "post_type": "Формат",
            "title": "Заголовок",
            "author_display": "Автор",
            "text": "Текст",
            "source": "Источник",
            "tags": "Хештеги",
        }
        widgets = {
            "post_type": forms.Select(attrs={"class": "input"}),
            "title": forms.TextInput(
                attrs={
                    "class": "input editor-title-input",
                    "placeholder": "Заголовок (необязательно)",
                    "maxlength": 60,
                }
            ),
            "text": forms.Textarea(
                attrs={
                    "class": "input editor-text-input",
                    "rows": 8,
                    "placeholder": "Пишите прямо здесь...",
                }
            ),
            "source": forms.TextInput(
                attrs={
                    "class": "input field-input",
                    "placeholder": "Например: Из дневника / Акустика",
                    "maxlength": 100,
                }
            ),
            "tags": forms.TextInput(
                attrs={
                    "class": "input field-input",
                    "placeholder": "лирика ночь душа",
                    "maxlength": 200,
                }
            ),
        }

    def clean_title(self):
        return self.cleaned_data["title"].strip()

    def clean_author_display(self):
        return self.cleaned_data["author_display"].strip()

    def clean_text(self):
        text = re.sub(r"\n{3,}", "\n\n", self.cleaned_data["text"].strip())
        if not text:
            raise forms.ValidationError("Пожалуйста, напишите текст публикации.")
        return text

    def clean_tags(self):
        tags = self.cleaned_data["tags"].strip()
        words = []
        for word in tags.replace(",", " ").split():
            word = word.lstrip("#").lower()
            if word and word not in words:
                words.append(word)
            if len(words) == 5:
                break
        return " ".join(words)

    def clean_frame(self):
        return self.cleaned_data.get("frame") or self.instance.frame or "none"

    def clean_frame_color(self):
        color = self.cleaned_data.get("frame_color") or self.instance.frame_color or "#1C1F24"
        if not _HEX_COLOR_RE.fullmatch(color):
            raise forms.ValidationError("Выберите корректный цвет рамки.")
        return color

    def clean_custom_background(self):
        background = self.cleaned_data.get("custom_background")
        if background in (None, ""):
            return None
        if not isinstance(background, dict):
            raise forms.ValidationError("Параметры фона указаны неверно.")

        mode = background.get("mode")
        color = background.get("c1")
        text_color = background.get("textColor")
        if (
            mode not in {"solid", "gradient"}
            or not isinstance(color, str)
            or not _HEX_COLOR_RE.fullmatch(color)
            or not isinstance(text_color, str)
            or not _HEX_COLOR_RE.fullmatch(text_color)
        ):
            raise forms.ValidationError("Параметры фона указаны неверно.")

        cleaned_background = {
            "mode": mode,
            "c1": color,
            "textColor": text_color,
        }
        if mode == "gradient":
            color2 = background.get("c2")
            angle = background.get("angle")
            if (
                not isinstance(color2, str)
                or not _HEX_COLOR_RE.fullmatch(color2)
                or type(angle) is not int
                or not 0 <= angle <= 360
            ):
                raise forms.ValidationError("Параметры градиента указаны неверно.")
            cleaned_background.update({"c2": color2, "angle": angle})
        return cleaned_background

    def save(self, commit=True):
        post = super().save(commit=False)
        if not settings.SUPABASE_REST_MODE:
            if commit:
                post.save()
            return post
        if not commit:
            return post

        values = {
            field_name: self.cleaned_data[field_name]
            for field_name in self.Meta.fields
        }
        if post.pk:
            row = update_post(
                post.pk,
                {**values, "updated_at": timezone.now().isoformat()},
                author_id=post.author_id,
            )
        else:
            now = timezone.now().isoformat()
            row = create_post(
                {
                    **values,
                    "author_id": post.author_id,
                    "created_at": now,
                    "updated_at": now,
                }
            )
        saved = post_model_from_row(row, author=post.author)
        self.instance = saved
        return saved
