from django.urls import path
from . import views_public, views_profile_edit

urlpatterns = [
    path('<uuid:author_id>/', views_public.profile_view, name='author_profile'),
    path('<uuid:author_id>/edit/', views_profile_edit.edit_profile, name='edit_profile'),
]