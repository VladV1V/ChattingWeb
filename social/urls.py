from django.urls import path, re_path
from . import views

app_name = "social"

urlpatterns = [
    # TODO: implement INBOX view
    path("authors/<uuid:author_serial>/inbox", views.author_inbox, name="author-inbox"),

    # COMMENTS APIs
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/comments", views.list_entry_comments, name="entry-comments"),       # GET: List comments, POST: Add comment
    path("entries/<path:entry_fqid>/comments", views.list_entry_fqid_comments, name="entry-fqid-comments"),                          # GET: List by entry fqid

    # LIKES APIs
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/likes", views.list_entry_likes, name="entry-likes"),               # GET: List likes, POST: Like
    path("entries/<path:entry_fqid>/likes", views.list_entry_fqid_likes, name="entry-fqid-likes"),                                   # GET: List likes by fqid

    # TODO: test this
    # LIKES on comments (path for fqid, which is a URL)
    path("comments/<path:comment_fqid>/likes", views.list_comment_likes, name="comment-likes"),

    # Follow & Friending APIs

    path('authors/<uuid:author_id>/follow/<uuid:target_id>/', views.follow_request, name='follow-request'),

    path('authors/<uuid:author_id>/follow-requests/', views.follow_requests_list, name='follow-requests-list'),

    path('authors/<uuid:author_id>/follow-requests/<int:request_id>/approve/', views.approve_follow, name='approve-follow'),

    path('authors/<uuid:author_id>/follow-requests/<int:request_id>/deny/', views.deny_follow, name='deny-follow'),

    path('authors/<uuid:author_id>/unfollow/<uuid:target_id>/', views.unfollow, name='unfollow'),

    # Toggle api for toggling follow button
    path("authors/<uuid:target_id>/follow_toggle/", views.follow_toggle, name="follow_toggle"),
]
