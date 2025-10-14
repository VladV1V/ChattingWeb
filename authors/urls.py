from django.urls import path
from . import views

urlpatterns = [
    path('', views.list_authors, name='list_authors'),
    path('<path:author_id>/', views.get_author, name='get_author'),
]