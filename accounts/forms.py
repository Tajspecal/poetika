from io import BytesIO

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    UserCreationForm,
)
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import InMemoryUploadedFile
from PIL import Image, ImageOps

from .models import Profile

User = get_user_model()


class LoginForm(AuthenticationForm):
    username = forms.CharField(
        label="Логин",
        widget=forms.TextInput(
            attrs={"autocomplete": "username", "autofocus": True}
        ),
    )
    remember = forms.BooleanField(
        required=False,
        label="Запомнить меня",
    )

    def clean(self):
        identifier = self.cleaned_data.get("username")
        if identifier and "@" in identifier:
            matches = User._default_manager.filter(email__iexact=identifier)
            if matches.count() != 1:
                raise self.get_invalid_login_error()
            self.cleaned_data["username"] = matches.get().get_username()
        return super().clean()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.order_fields(("username", "password", "remember"))
        self.fields["username"].label = "Логин"
        self.fields["password"].label = "Пароль"
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "input")
        self.fields["username"].widget.attrs.update(
            {
                "class": "input input--prefixed",
                "autocapitalize": "none",
                "placeholder": "ник",
            }
        )
        self.fields["password"].widget.attrs.update(
            {"class": "input input--password", "autocomplete": "current-password"}
        )
        self.fields["remember"].widget.attrs["class"] = "check__input"


class RegistrationForm(UserCreationForm):
    name = forms.CharField(label="Имя", max_length=150)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username",)
        labels = {"username": "Логин"}
        widgets = {
            "username": forms.TextInput(attrs={"autocomplete": "username"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.order_fields(("name", "username", "password1", "password2"))
        self.fields["username"].label = "Логин"
        self.fields["password1"].label = "Пароль"
        self.fields["password2"].label = "Повторите пароль"
        self.fields["username"].widget.attrs["autocapitalize"] = "none"
        self.fields["name"].widget.attrs["placeholder"] = "Анна Ахматова"
        self.fields["username"].widget.attrs["placeholder"] = "ник"
        self.fields["password1"].widget.attrs["placeholder"] = "Минимум 4 символа"
        self.fields["username"].help_text = ""
        self.fields["password1"].help_text = "Минимум 4 символа."
        self.fields["password2"].help_text = ""
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "input")
        self.fields["username"].widget.attrs["class"] = (
            "input input--prefixed"
        )
        for field_name in ("password1", "password2"):
            self.fields[field_name].widget.attrs["class"] = (
                "input input--password"
            )

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data["name"].strip()
        if commit:
            user.save()
            self.save_m2m()
        return user

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip()
        if username and User._default_manager.filter(
            username__iexact=username
        ).exists():
            raise ValidationError("Этот логин уже занят.")
        return username

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise ValidationError("Введите имя.")
        return name


class ProfileForm(forms.ModelForm):
    name = forms.CharField(label="Имя", max_length=150)

    class Meta:
        model = Profile
        fields = ("bio", "avatar", "avatar_color")
        widgets = {
            "bio": forms.Textarea(
                attrs={
                    "rows": 4,
                    "maxlength": 160,
                    "placeholder": "Пишу стихи о городе и тишине",
                    "class": "input",
                }
            ),
            "avatar": forms.FileInput(
                attrs={
                    "class": "avatar-upload__input",
                    "accept": "image/*",
                    "aria-hidden": "true",
                    "tabindex": "-1",
                }
            ),
            "avatar_color": forms.HiddenInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].initial = self.instance.user.first_name
        self.fields["name"].widget.attrs.update(
            {
                "class": "input",
                "autocomplete": "name",
                "placeholder": "Анна Ахматова",
            }
        )
        self.fields["bio"].label = "О себе"
        self.fields["avatar"].label = "Фото профиля"
        self.fields["avatar_color"].label = "Цвет аватара"

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise ValidationError("Введите имя.")
        return name

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        if not avatar:
            return avatar

        try:
            with Image.open(avatar) as source:
                source.seek(0)
                image = ImageOps.exif_transpose(source)
                image = ImageOps.fit(
                    image,
                    (144, 144),
                    method=Image.Resampling.LANCZOS,
                    centering=(0.5, 0.5),
                )
                if image.mode in ("RGBA", "LA") or "transparency" in image.info:
                    background = Image.new("RGB", image.size, "white")
                    background.paste(image, mask=image.getchannel("A"))
                    image = background
                elif image.mode != "RGB":
                    image = image.convert("RGB")

                output = BytesIO()
                image.save(
                    output,
                    format="JPEG",
                    quality=72,
                    optimize=True,
                    progressive=True,
                )
        except (OSError, ValueError):
            raise ValidationError("Выберите корректный файл изображения.")

        output.seek(0)
        return InMemoryUploadedFile(
            file=output,
            field_name="avatar",
            name="avatar.jpg",
            content_type="image/jpeg",
            size=output.getbuffer().nbytes,
            charset=None,
        )

    def save(self, commit=True):
        profile = super().save(commit=commit)
        profile.user.first_name = self.cleaned_data["name"].strip()
        if commit:
            profile.user.save(update_fields=["first_name"])
        return profile


class AccountDeleteForm(forms.Form):
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(
            attrs={
                "class": "input input--password",
                "autocomplete": "current-password",
            }
        ),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_password(self):
        password = self.cleaned_data["password"]
        if not self.user.check_password(password):
            raise ValidationError("Неверный пароль.")
        return password
