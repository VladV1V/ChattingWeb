from django.urls import path

from authors import views


app_name = "authors"
urlpatterns = [
    path('', views.authors_list_view, name='authors_list'),
    path('<uuid:author_id>/', views.profile_view, name='author_profile'),
    path('<uuid:author_id>/edit/', views.edit_profile, name='edit_profile'),
    path('signup/', views.signup, name='signup'),
    path('pending_approval/', views.pending_approval, name='pending_approval'),
]