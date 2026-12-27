from django.contrib import admin

from .models import PostReport


@admin.register(PostReport)
class PostReportAdmin(admin.ModelAdmin):
    list_display = ("post", "reporter", "reason", "created_at")
    list_filter = ("reason", "created_at")
    search_fields = ("post__title", "post__text", "reporter__username", "details")
    readonly_fields = ("post", "reporter", "reason", "details", "created_at")
