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
from django.urls import path, include
from social.views import home
from authors import views as author_views
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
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
]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if _HAVE_SPECTACULAR:
    urlpatterns += [
        # OpenAPI schema & Swagger UI
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
        path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    ]