from django.urls import path

from . import views

app_name = "chat"

urlpatterns = [
    path("", views.chats, name="chats"),
    path("api/notes/", views.note_list, name="note-list"),
    path("api/notes/save/", views.note_save, name="note-save"),
    path("api/notes/delete/", views.note_delete, name="note-delete"),
    path("api/notes/<int:note_id>/reply/", views.note_reply, name="note-reply"),
    path("<int:conversation_id>/open/", views.open_conversation, name="open-conversation"),
    path("<int:conversation_id>/send/", views.send_message, name="send-message"),
]
