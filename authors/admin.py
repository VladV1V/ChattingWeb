"""
We used cursor to generate code to fix admin approval.
"""

from django.contrib import admin
from .models import Author, RemoteNode


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ('display_name', 'user', 'is_approved', 'host', 'url')
    search_fields = ('display_name', 'user__username')
    list_filter = ('host', 'is_approved')  # ADD is_approved to filter
    list_editable = ('is_approved',)  # ADD THIS to approve quickly
    
    actions = ['approve_authors', 'unapprove_authors']  # Bulk actions
    
    def approve_authors(self, request, queryset):
        queryset.update(is_approved=True)
    approve_authors.short_description = "Approve selected authors"
    
    def unapprove_authors(self, request, queryset):
        queryset.update(is_approved=False)
    unapprove_authors.short_description = "Unapprove selected authors"

@admin.register(RemoteNode)
class RemoteNodeAdmin(admin.ModelAdmin):
    list_display = ('display_name', 'url', 'username', 'is_active')
    list_filter = ('is_active',)
    list_editable = ('is_active',)
    search_fields = ('display_name', 'url')