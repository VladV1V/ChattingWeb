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
<<<<<<< HEAD

    path(
        "stream/",
        views.stream,
        name="stream",
    ),

]
=======
]
>>>>>>> fbcc32be861a65906358dd1b99b231e1d9947a5a
