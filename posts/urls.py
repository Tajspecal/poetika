from django.urls import path
from django.views.generic import RedirectView

from . import views

app_name = "posts"

urlpatterns = [
    path("feed/", views.feed, name="feed"),
    path("search/", views.search, name="search"),
    path("api/search/page/", views.search_page, name="search-page"),
    path("api/search/", views.search_api, name="search-api"),
    path("api/feed/", views.feed_page, name="feed-api"),
    path("chats/", RedirectView.as_view(pattern_name="chat:chats"), name="chats"),
    path("create/", views.create_post, name="create"),
    path("<int:pk>/edit/", views.edit_post, name="edit"),
    path("<int:pk>/delete/", views.delete_post, name="delete"),
    path("<int:pk>/like/", views.toggle_post_like, name="toggle-like"),
    path("<int:pk>/api/like/", views.toggle_post_like_json, name="toggle-like-json"),
    path("<int:pk>/api/bookmark/", views.toggle_post_bookmark, name="toggle-bookmark"),
    path("<int:pk>/api/share/", views.record_post_share, name="record-share"),
    path("<int:pk>/api/report/", views.report_post, name="report"),
    path("<int:pk>/api/comment/", views.add_post_comment, name="add-comment"),
    path("<int:pk>/api/transliterate/", views.transliterate_post, name="transliterate"),
    path("<int:pk>/", views.post_detail, name="detail"),
]
