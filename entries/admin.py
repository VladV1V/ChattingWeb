from django.contrib import admin
from .models import Entry

@admin.register(Entry)
class EntryAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "visibility", "is_deleted", "updated_at")
    list_filter = ("visibility", "is_deleted")
    search_fields = ("title", "content")
