"""URL patterns for the reusable Keycloak Allauth flow."""

from django.urls import include, path

from setu_keycloak.django_allauth.views import admin_login_redirect, keycloak_logout


urlpatterns = [
    path("admin/logout/", keycloak_logout, name="keycloak_logout"),
    path("admin/login/", admin_login_redirect),
    path("accounts/", include("allauth.urls")),
]
