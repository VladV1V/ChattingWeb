from django.contrib import admin
from .models import Comment, Like, Follow

@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("id", "author", "content_type", "entry", "published")
    list_filter = ("content_type", "published")
    search_fields = ("id", "author__display_name", "entry", "comment")
    ordering = ("-published",)


@admin.register(Like)
class LikeAdmin(admin.ModelAdmin):
    list_display = ("id", "author", "object", "published")
    search_fields = ("id", "author__display_name", "object")
    ordering = ("-published",)


@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):
    list_display = ("from_author", "to_author", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("from_author__display_name", "to_author__display_name")
    ordering = ("-created_at",)
