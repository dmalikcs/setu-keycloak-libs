"""Reusable django-allauth settings for Keycloak login."""

import os
from collections.abc import Sequence
from typing import Any

from django.core.exceptions import ImproperlyConfigured
from django.urls import reverse_lazy


ALLAUTH_APPS = [
    "django.contrib.sites",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.openid_connect",
]
ALLAUTH_MIDDLEWARE = ["allauth.account.middleware.AccountMiddleware"]

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]


def _role_setting(name: str, defaults: set[str]) -> set[str]:
    configured = os.environ.get(name)
    if configured is None:
        return defaults
    roles = {role.strip() for role in configured.split(",") if role.strip()}
    if not roles:
        raise ImproperlyConfigured(f"{name} must contain at least one role.")
    return roles


def build_allauth_settings(
    *,
    installed_apps: Sequence[str],
    middleware: Sequence[str],
) -> dict[str, Any]:
    """Return Django settings with the Keycloak-compatible Allauth integration."""
    return {
        "INSTALLED_APPS": [
            *installed_apps,
            *(app for app in ALLAUTH_APPS if app not in installed_apps),
        ],
        "SITE_ID": 1,
        "MIDDLEWARE": [
            *middleware,
            *(item for item in ALLAUTH_MIDDLEWARE if item not in middleware),
        ],
        "AUTHENTICATION_BACKENDS": AUTHENTICATION_BACKENDS.copy(),
        "ACCOUNT_ADAPTER": (
            "setu_keycloak.django_allauth.adapters.NoLocalSignupAccountAdapter"
        ),
        "SOCIALACCOUNT_ADAPTER": (
            "setu_keycloak.django_allauth.adapters.KeycloakSocialAdapter"
        ),
        "SOCIALACCOUNT_LOGIN_ON_GET": True,
        "SOCIALACCOUNT_AUTO_SIGNUP": True,
        "SOCIALACCOUNT_STORE_TOKENS": False,
        "ACCOUNT_EMAIL_VERIFICATION": "none",
        "KEYCLOAK_DJANGO_ADMIN_STAFF_ROLES": _role_setting(
            "KEYCLOAK_DJANGO_ADMIN_STAFF_ROLES", {"django-admin-staff"}
        ),
        "KEYCLOAK_DJANGO_ADMIN_SUPERUSER_ROLES": _role_setting(
            "KEYCLOAK_DJANGO_ADMIN_SUPERUSER_ROLES",
            {"django-admin-superuser"},
        ),
        "KEYCLOAK_API_ALLOWED_ROLES": _role_setting(
            "KEYCLOAK_API_ALLOWED_ROLES", {"api-user", "api-admin"}
        ),
    }


def build_keycloak_url_settings(
    *,
    force_script_name: str | None = None,
    login_redirect_url: str = "/admin/",
) -> dict[str, Any]:
    """Return login and cookie settings for a Keycloak-enabled service."""
    prefix = (
        os.environ.get("FORCE_SCRIPT_NAME", "")
        if force_script_name is None
        else force_script_name
    )
    name = prefix.strip("/").replace("-", "_") or "core"

    return {
        "LOGIN_URL": reverse_lazy(
            "openid_connect_login", kwargs={"provider_id": "keycloak"}
        ),
        "LOGIN_REDIRECT_URL": login_redirect_url,
        "SESSION_COOKIE_NAME": f"{name}_sessionid",
        "CSRF_COOKIE_NAME": f"{name}_csrftoken",
        "SESSION_COOKIE_PATH": prefix or "/",
        "CSRF_COOKIE_PATH": prefix or "/",
    }
