from django.urls import path, re_path
from . import views

urlpatterns = [
    path("authors/<uuid:author_serial>/inbox", views.AuthorInboxView.as_view(), name="author-inbox"),
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/comments", views.EntryCommentsView.as_view(), name="entry-comments"),
    path("entries/<path:entry_fqid>/comments", views.EntryFQIDCommentsView.as_view(), name="entry-fqid-comments"),
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/likes", views.EntryLikesView.as_view(), name="entry-likes"),
    path("entries/<path:entry_fqid>/likes", views.EntryFQIDLikesView.as_view(), name="entry-fqid-likes"),
    re_path(r"^authors/(?P<author_serial>[0-9a-f-]+)/entries/(?P<entry_serial>[0-9a-f-]+)/comments/(?P<comment_fqid>.+)/likes$", views.CommentLikesView.as_view(), name="comment-likes"),
]
