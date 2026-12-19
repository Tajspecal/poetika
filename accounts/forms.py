from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError

from .models import Profile

User = get_user_model()


class LoginForm(AuthenticationForm):
    username = forms.CharField(
        label="Электронная почта или логин",
        widget=forms.TextInput(
            attrs={"autocomplete": "username", "autofocus": True}
        ),
    )

    def clean(self):
        identifier = self.cleaned_data.get("username")
        if identifier and "@" in identifier:
            matches = User._default_manager.filter(email__iexact=identifier)
            if matches.count() != 1:
                raise self.get_invalid_login_error()
            self.cleaned_data["username"] = matches.get().get_username()
        return super().clean()


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(label="Электронная почта")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")
        labels = {"username": "Логин"}
        widgets = {
            "username": forms.TextInput(attrs={"autocomplete": "username"}),
        }

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip()
        if username and User._default_manager.filter(
            username__iexact=username
        ).exists():
            raise ValidationError("Этот логин уже занят.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User._default_manager.filter(email__iexact=email).exists():
            raise ValidationError("Аккаунт с такой почтой уже существует.")
        return email


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ("bio", "avatar")
        widgets = {
            "bio": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Расскажите о себе"}
            ),
        }
