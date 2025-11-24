from django.urls import path, re_path

from authors import api_views
from . import views

app_name = "social"

urlpatterns = [
    # TODO: implement INBOX view
    path("authors/<uuid:author_serial>/inbox", views.author_inbox, name="author-inbox"),
    path("authors/<uuid:author_serial>/inbox/", views.author_inbox, name="author-inbox-slash"),

    # COMMENTS APIs

    # GET: List comments (local)
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/comments", views.list_entry_comments, name="entry-comments"),
    # POST: Make a comment (local)
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/comments/create", views.create_entry_comment, name="create_entry_comment"),

    # GET: List by entry fqid
    path("entries/<path:entry_fqid>/comments", views.list_entry_fqid_comments, name="entry-fqid-comments"),
    

    # LIKES APIs
    # GET: List likes (local)
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/likes", views.list_entry_likes, name="entry-likes"),
    # POST: Create a like (local)
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/likes/create", views.create_entry_like, name="create_entry_like"),
    # GET: List likes by fqid
    path("entries/<path:entry_fqid>/likes", views.list_entry_fqid_likes, name="entry-fqid-likes"),

    # TODO: test this
    # LIKES on comments (path for fqid, which is a URL)
    path("comments/<path:comment_fqid>/likes", views.list_comment_likes, name="comment-likes"),
    # POST: Create a like on a comment (local)
    path("comments/<path:comment_fqid>/likes/create", views.create_comment_like, name="create_comment_like"),

    # Follow & Friending APIs
    path('authors/<uuid:author_id>/follow/<uuid:target_id>/', views.follow_request, name='follow-request'),

    path('authors/<uuid:author_id>/follow-requests/', views.follow_requests_list, name='follow-requests-list'),

    path('authors/<uuid:author_id>/follow-requests/<int:request_id>/approve/', views.approve_follow, name='approve-follow'),

    path('authors/<uuid:author_id>/follow-requests/<int:request_id>/deny/', views.deny_follow, name='deny-follow'),

    path('authors/<uuid:author_id>/unfollow/<uuid:target_id>/', views.unfollow, name='unfollow'),

    # Toggle api for toggling follow button
    path("authors/<uuid:target_id>/follow_toggle/", views.follow_toggle, name="follow_toggle"),
    path('api/authors/<uuid:author_id>', api_views.author_api_detail, name='api-author-detail'),
    path('api/authors/<uuid:author_id>/inbox', api_views.inbox_view, name='api-author-inbox'),
    path('api/authors/<uuid:author_id>/inbox/', api_views.inbox_view, name='api-author-inbox-slash'),

]
