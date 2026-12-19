from django import forms

from .models import Post


class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = (
            "post_type",
            "title",
            "text",
            "source",
            "tags",
            "theme",
            "font",
            "align",
            "font_size",
        )
        labels = {
            "post_type": "Формат",
            "title": "Заголовок",
            "text": "Текст",
            "source": "Источник",
            "tags": "Хештеги",
        }
        widgets = {
            "post_type": forms.Select(attrs={"class": "input"}),
            "title": forms.TextInput(attrs={"class": "input", "placeholder": "Заголовок (необязательно)", "maxlength": 80}),
            "text": forms.Textarea(attrs={"class": "input", "rows": 8, "placeholder": "Пишите прямо здесь..."}),
            "source": forms.TextInput(attrs={"class": "input", "placeholder": "Необязательно"}),
            "tags": forms.TextInput(attrs={"class": "input", "placeholder": "лирика ночь душа"}),
            "theme": forms.HiddenInput(),
            "font": forms.HiddenInput(),
            "align": forms.HiddenInput(),
            "font_size": forms.HiddenInput(),
        }

    def clean_title(self):
        return self.cleaned_data["title"].strip()

    def clean_text(self):
        text = self.cleaned_data["text"].strip()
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
