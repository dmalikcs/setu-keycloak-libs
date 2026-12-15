"""URL patterns for the reusable Keycloak Allauth flow."""

from django.conf import settings
from django.urls import include, path

from setu_keycloak.django_allauth.views import admin_login_redirect, keycloak_logout

if getattr(settings, "KEYCLOAK_ENABLED", True) and getattr(
    settings, "KEYCLOAK_DJANGO_ADMIN_ENABLED", True
):
    urlpatterns = [
        path("admin/logout/", keycloak_logout, name="keycloak_logout"),
        path("admin/login/", admin_login_redirect),
        path("accounts/", include("allauth.urls")),
    ]
else:
    urlpatterns = []
