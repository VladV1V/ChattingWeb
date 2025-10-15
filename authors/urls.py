from django.urls import path
from . import views

urlpatterns = [
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),

    # API endpoints
    path('api/authors/', views.list_authors, name='list_authors'),
]