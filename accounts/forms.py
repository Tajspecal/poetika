from io import BytesIO

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
)
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import InMemoryUploadedFile
from PIL import Image, ImageOps

from .models import Profile
from config.supabase import (
    create_user,
    get_supabase_admin_client,
    save_profile,
    select_rows,
    update_user,
)

User = get_user_model()


class SupabasePasswordChangeForm(forms.Form):
    old_password = forms.CharField(
        label="Старый пароль",
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )
    new_password1 = forms.CharField(
        label="Новый пароль",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    new_password2 = forms.CharField(
        label="Подтверждение нового пароля",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "input input--password"

    def clean_old_password(self):
        password = self.cleaned_data["old_password"]
        if not self.user.check_password(password):
            raise ValidationError("Неверный старый пароль.")
        return password

    def clean_new_password2(self):
        password1 = self.cleaned_data.get("new_password1")
        password2 = self.cleaned_data["new_password2"]
        if password1 and password1 != password2:
            raise ValidationError("Пароли не совпадают.")
        validate_password(password2, self.user)
        return password2

    def save(self):
        if not self.is_valid():
            raise ValueError("Cannot save an invalid password change form.")
        update_user(
            self.user,
            {"password": make_password(self.cleaned_data["new_password1"])},
        )
        return self.user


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
            if settings.SUPABASE_REST_MODE:
                escaped_identifier = (
                    identifier.replace("\\", "\\\\")
                    .replace("%", "\\%")
                    .replace("_", "\\_")
                )
                matches = select_rows(
                    get_supabase_admin_client()
                    .table("auth_user")
                    .select("username,email")
                    .ilike("email", escaped_identifier)
                    .limit(2)
                )
                matches = [
                    row for row in matches
                    if row.get("email", "").casefold() == identifier.casefold()
                ]
                if len(matches) != 1:
                    raise self.get_invalid_login_error()
                self.cleaned_data["username"] = matches[0]["username"]
            else:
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


class RegistrationForm(forms.Form):
    name = forms.CharField(label="Имя", max_length=150)
    username = forms.CharField(
        label="Логин",
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "username"}),
    )
    password1 = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="Повторите пароль",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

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
        if settings.SUPABASE_REST_MODE:
            if not commit:
                raise ValueError("Supabase users must be created with commit=True.")
            return create_user(
                username=self.cleaned_data["username"],
                first_name=self.cleaned_data["name"].strip(),
                password=self.cleaned_data["password1"],
            )
        user = User(
            username=self.cleaned_data["username"],
            first_name=self.cleaned_data["name"].strip(),
        )
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user

    def clean_password2(self):
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data["password2"]
        if password1 and password1 != password2:
            raise ValidationError("Пароли не совпадают.")
        validate_password(password2)
        return password2

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip()
        if settings.SUPABASE_REST_MODE:
            escaped_username = (
                username.replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            matches = select_rows(
                get_supabase_admin_client()
                .table("auth_user")
                .select("username")
                .ilike("username", escaped_username)
                .limit(2)
            )
            if any(row["username"].casefold() == username.casefold() for row in matches):
                raise ValidationError("Этот логин уже занят.")
            return username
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


class ProfileForm(forms.Form):
    name = forms.CharField(label="Имя", max_length=150)
    bio = forms.CharField(
        label="О себе",
        required=False,
        max_length=500,
        widget=forms.Textarea(
            attrs={
                "rows": 4,
                "maxlength": 160,
                "placeholder": "Пишу стихи о городе и тишине",
                "class": "input",
            }
        ),
    )
    avatar = forms.FileField(
        label="Фото профиля",
        required=False,
        widget=forms.FileInput(
            attrs={
                "class": "avatar-upload__input",
                "accept": "image/*",
                "aria-hidden": "true",
                "tabindex": "-1",
            }
        ),
    )
    avatar_color = forms.ChoiceField(
        label="Цвет аватара",
        choices=Profile.AVATAR_COLORS,
        initial=1,
        widget=forms.HiddenInput(),
    )

    def __init__(self, *args, instance=None, **kwargs):
        self.instance = instance or Profile()
        super().__init__(*args, **kwargs)
        self.fields["name"].initial = self.instance.user.first_name
        self.fields["bio"].initial = self.instance.bio
        self.fields["avatar_color"].initial = self.instance.avatar_color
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
        profile = self.instance
        profile.bio = self.cleaned_data["bio"]
        if self.cleaned_data.get("avatar") is not None:
            profile.avatar = self.cleaned_data["avatar"]
        profile.avatar_color = int(self.cleaned_data["avatar_color"])
        profile.user.first_name = self.cleaned_data["name"].strip()
        if commit:
            if settings.SUPABASE_REST_MODE:
                profile = save_profile(profile)
                update_user(profile.user, {"first_name": profile.user.first_name})
            else:
                profile.save()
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
