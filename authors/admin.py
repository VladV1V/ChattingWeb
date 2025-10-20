from django.contrib import admin
from .models import Author

@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ('display_name', 'user', 'host', 'url')
    search_fields = ('display_name', 'user__username')
    list_filter = ('host',)