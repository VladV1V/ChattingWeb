# entries/urls.py
from django.urls import path
from . import views


app_name = "entries"

urlpatterns = [
    path(
        "authors/<slug:author_serial>/entries/new/",
        views.entry_create,
        name="create",
    ),
    path(
        "authors/<slug:author_serial>/entries/<uuid:entry_id>/",
        views.entry_detail,
        name="detail",
    ),
    path(
        "authors/<slug:author_serial>/entries/<uuid:entry_id>/edit/",
        views.entry_edit,
        name="edit",
    ),
    path(
        "authors/<slug:author_serial>/entries/<uuid:entry_id>/delete/",
        views.entry_delete,
        name="delete",
    ),

    path(
        "stream/",
        views.stream,
        name="stream",
    ),

]
