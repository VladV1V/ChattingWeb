from django.urls import path

from authors import views, api_views

app_name = "authors"
urlpatterns = [
    path('', views.authors_list_view, name='authors_list'),
    path('<uuid:author_id>/', views.profile_view, name='author_profile'),
    path('<uuid:author_id>/edit/', views.edit_profile, name='edit_profile'),
    path('signup/', views.signup, name='signup'),
    path('pending_approval/', views.pending_approval, name='pending_approval'),
    path('api/authors/<uuid:author_id>/inbox/', api_views.inbox_view, name='author_inbox'),
    path('find-remote/', views.find_remote_author_page, name='find_remote_author_page'),
    path('fetch-remote/', views.fetch_remote_author, name='fetch_remote_author'),
    path('api/authors/<uuid:author_id>', api_views.author_api_detail, name='author_api_detail'),
    path('api/authors/<uuid:author_id>/posts/', api_views.author_posts_api, name='author_posts_api'),


]