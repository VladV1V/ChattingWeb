"""
URL configuration for socialdistribution project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include, re_path
from social.views import home
from authors import views as author_views, api_views
from authors import api_views as author_api_views
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve as django_static_serve
import re
from . import views
from social.api import (
    ping,
    api_create_entry_comment,
    api_list_entry_comments,
    api_list_entry_likes,
    api_create_entry_like,
    api_list_comment_likes,
    api_create_comment_like,
    api_follow_request,
    api_follow_requests_list,
    api_approve_follow,
    api_deny_follow,
    api_follow_toggle,
)
try:
    from importlib import import_module as _import_module
    _spec_views = _import_module("drf_spectacular.views")
    SpectacularAPIView = _spec_views.SpectacularAPIView
    SpectacularSwaggerView = _spec_views.SpectacularSwaggerView
    SpectacularRedocView = _spec_views.SpectacularRedocView
    _HAVE_SPECTACULAR = True
except Exception:
    _HAVE_SPECTACULAR = False


urlpatterns = [
    path("admin/", admin.site.urls),

    path("", home, name="home"),

    path('authors/', include('authors.urls')),
    path("", include("entries.urls")),
    path("", include("social.urls")),

    path("signup/", author_views.signup, name="signup"),
    path("accounts/signup/", author_views.signup),

    path("accounts/login/", auth_views.LoginView.as_view(
        template_name="registration/login.html"
    ), name="login"),

    path("accounts/", include("django.contrib.auth.urls")),
    path("api/ping/", ping, name="api-ping"),

    path("api/comments/<path:comment_fqid>/likes", api_list_comment_likes, name="api-list-comment-likes"),
    path("api/comments/<path:comment_fqid>/likes/create", api_create_comment_like, name="api-create-comment-like"),
    
    path("api/authors/<uuid:author_id>/posts/<uuid:post_id>/comments", api_views.author_post_comments, name="api-author-post-comments"),
    path("api/authors/<uuid:author_id>/posts/<uuid:post_id>/likes", api_views.author_post_likes, name="api-author-post-likes"),
    path("api/authors/<uuid:author_serial>/entries/<uuid:entry_serial>/comments/create", api_create_entry_comment, name="api-create-entry-comment"),
    path("api/authors/<uuid:author_serial>/entries/<uuid:entry_serial>/likes", api_list_entry_likes, name="api-list-entry-likes"),
    path("api/authors/<uuid:author_serial>/entries/<uuid:entry_serial>/likes/create", api_create_entry_like, name="api-create-entry-like"),
    path("api/authors/<uuid:author_id>/follow/<uuid:target_id>/", api_follow_request, name="api-follow-request"),
    path("api/authors/<uuid:author_id>/follow-requests/", api_follow_requests_list, name="api-follow-requests-list"),
    path("api/authors/<uuid:author_id>/follow-requests/<int:request_id>/approve/", api_approve_follow, name="api-approve-follow"),
    path("api/authors/<uuid:author_id>/follow-requests/<int:request_id>/deny/", api_deny_follow, name="api-deny-follow"),
    path("api/authors/<uuid:target_id>/follow_toggle/", api_follow_toggle, name="api-follow-toggle"),
    path('api/authors/<uuid:author_id>/posts/', author_api_views.author_posts_api, name='author_posts_api'),

    # Authors API
    path('api/authors/', api_views.authors_list_api, name='api-authors-list'),
    path('api/authors/<uuid:author_id>/', api_views.author_api_detail, name='api-author-detail'),

    # Inbox API
    path('api/authors/<uuid:author_id>/inbox/', api_views.inbox_view, name='api-author-inbox'),

    # Entries API
    path('api/authors/<uuid:author_id>/entries/', author_api_views.author_posts_api, name='author_entries_api'),
    path("api/authors/<uuid:author_serial>/entries/<uuid:entry_serial>", api_views.author_entry_api, name="api-author-entry-detail"),
    
    # Comments API
    path("api/authors/<uuid:author_serial>/entries/<uuid:entry_serial>/comments", api_views.author_entry_comments, name="api-author-entry-comments"),

    # Likes API
]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if not settings.DEBUG and settings.MEDIA_URL.startswith("/"):
    media_prefix = settings.MEDIA_URL.lstrip("/").rstrip("/")
    if media_prefix:
        urlpatterns += [
            re_path(
                rf"^{re.escape(media_prefix)}/(?P<path>.*)$",
                django_static_serve,
                {"document_root": settings.MEDIA_ROOT},
            )
        ]

if _HAVE_SPECTACULAR:
    urlpatterns += [
        # OpenAPI schema & Swagger UI
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
        path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    ]

handler404 = "socialdistribution.views.custom_404"