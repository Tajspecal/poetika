from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.AccountLoginView.as_view(), name="login"),
    path("register/", views.register, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("profile/", views.my_profile, name="my-profile"),
    path("profile/edit/", views.edit_profile, name="edit-profile"),
    path("u/<str:username>/", views.public_profile, name="public-profile"),
    path(
        "u/<str:username>/follow/",
        views.toggle_follow,
        name="toggle-follow",
    ),
    path(
        "u/<str:username>/<str:kind>/",
        views.connections,
        name="connections",
    ),
]
