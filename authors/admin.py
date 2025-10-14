from django.contrib import admin

from authors.models import Author

# Register your models here.
@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ('displayName', 'id', 'host')