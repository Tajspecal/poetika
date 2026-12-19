from django.urls import path

from . import views

app_name = "posts"

urlpatterns = [
    path("create/", views.create_post, name="create"),
    path("<int:pk>/edit/", views.edit_post, name="edit"),
    path("<int:pk>/delete/", views.delete_post, name="delete"),
    path("<int:pk>/", views.post_detail, name="detail"),
]
