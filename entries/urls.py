# entries/urls.py
from django.urls import path
from . import views

app_name = "entries"

urlpatterns = [
    path(
        "authors/<uuid:author_id>/entries/new/",
        views.entry_create,
        name="create",
    ),
    path(
        "authors/<uuid:author_id>/entries/<uuid:entry_id>/",
        views.entry_detail,
        name="detail",
    ),
    path(
        "authors/<uuid:author_id>/entries/<uuid:entry_id>/edit/",
        views.entry_edit,
        name="edit",
    ),
    path(
        "authors/<uuid:author_id>/entries/<uuid:entry_id>/delete/",
        views.entry_delete,
        name="delete",
    ),

    # path(
    #     "stream/",
    #     views.stream,
    #     name="stream",
    # ),

    path(
        "",
        views.stream,
        name="stream",
    ),

    path('authors/<uuid:author_id>/entries/new/', views.create_entry, name='create_entry'),

]
