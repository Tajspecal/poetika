from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.AccountLoginView.as_view(), name="login"),
    path("register/", views.register, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("profile/", views.my_profile, name="my-profile"),
    path("settings/", views.settings_view, name="settings"),
    path("settings/language/", views.set_language, name="set-language"),
    path("profile/edit/", views.edit_profile, name="edit-profile"),
    path("profile/password/", views.change_password, name="change-password"),
    path("profile/delete/", views.delete_account, name="delete-account"),
    path("u/<str:username>/", views.public_profile, name="public-profile"),
    path(
        "u/<str:username>/follow/",
        views.toggle_follow,
        name="toggle-follow",
    ),
    path(
        "u/<str:username>/api/follow/",
        views.toggle_follow_json,
        name="toggle-follow-json",
    ),
    path(
        "u/<str:username>/api/follower/<str:follower_username>/remove/",
        views.remove_follower,
        name="remove-follower",
    ),
    path(
        "u/<str:username>/<str:kind>/",
        views.connections,
        name="connections",
    ),
    path(
        "section/<str:section_name>/",
        views.section,
        name="section",
    ),
]
