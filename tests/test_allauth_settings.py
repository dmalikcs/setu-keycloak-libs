import pytest
from django.core.exceptions import ImproperlyConfigured

from setu_keycloak.django_allauth.settings import (
    build_allauth_settings,
    build_keycloak_url_settings,
)


def test_build_allauth_settings_adds_required_apps_and_defaults(monkeypatch):
    monkeypatch.delenv("KEYCLOAK_DJANGO_ADMIN_STAFF_ROLES", raising=False)
    monkeypatch.delenv("KEYCLOAK_DJANGO_ADMIN_SUPERUSER_ROLES", raising=False)
    monkeypatch.delenv("KEYCLOAK_API_ALLOWED_ROLES", raising=False)
    settings = build_allauth_settings(
        installed_apps=["django.contrib.auth", "setu_keycloak"],
        middleware=["django.contrib.sessions.middleware.SessionMiddleware"],
    )

    assert "allauth" in settings["INSTALLED_APPS"]
    assert "django.contrib.sites" in settings["INSTALLED_APPS"]
    assert "allauth.account.middleware.AccountMiddleware" in settings["MIDDLEWARE"]
    assert settings["SOCIALACCOUNT_AUTO_SIGNUP"] is True
    assert settings["ACCOUNT_ADAPTER"] == (
        "setu_keycloak.django_allauth.adapters.NoLocalSignupAccountAdapter"
    )
    assert settings["SOCIALACCOUNT_ADAPTER"] == (
        "setu_keycloak.django_allauth.adapters.KeycloakSocialAdapter"
    )
    assert settings["KEYCLOAK_DJANGO_ADMIN_STAFF_ROLES"] == {
        "django-admin-staff"
    }
    assert settings["KEYCLOAK_DJANGO_ADMIN_SUPERUSER_ROLES"] == {
        "django-admin-superuser"
    }
    assert settings["KEYCLOAK_API_ALLOWED_ROLES"] == {"api-user", "api-admin"}


def test_build_allauth_settings_does_not_duplicate_apps_or_middleware():
    settings = build_allauth_settings(
        installed_apps=["django.contrib.sites", "allauth"],
        middleware=["allauth.account.middleware.AccountMiddleware"],
    )

    assert settings["INSTALLED_APPS"].count("allauth") == 1
    assert settings["MIDDLEWARE"].count(
        "allauth.account.middleware.AccountMiddleware"
    ) == 1


def test_build_allauth_settings_rejects_empty_role_mapping(monkeypatch):
    monkeypatch.setenv("KEYCLOAK_API_ALLOWED_ROLES", " , ")

    with pytest.raises(
        ImproperlyConfigured, match="KEYCLOAK_API_ALLOWED_ROLES"
    ):
        build_allauth_settings(installed_apps=[], middleware=[])


def test_build_keycloak_url_settings_uses_script_prefix_for_cookie_scope(monkeypatch):
    monkeypatch.setenv("FORCE_SCRIPT_NAME", "/iot-service")

    settings = build_keycloak_url_settings()

    assert settings["LOGIN_REDIRECT_URL"] == "/admin/"
    assert settings["SESSION_COOKIE_NAME"] == "iot_service_sessionid"
    assert settings["CSRF_COOKIE_NAME"] == "iot_service_csrftoken"
    assert settings["SESSION_COOKIE_PATH"] == "/iot-service"
    assert settings["CSRF_COOKIE_PATH"] == "/iot-service"


def test_build_keycloak_url_settings_allows_script_prefix_override(monkeypatch):
    monkeypatch.setenv("FORCE_SCRIPT_NAME", "/ignored")

    settings = build_keycloak_url_settings(force_script_name="")

    assert settings["SESSION_COOKIE_NAME"] == "core_sessionid"
    assert settings["CSRF_COOKIE_NAME"] == "core_csrftoken"
    assert settings["SESSION_COOKIE_PATH"] == "/"
    assert settings["CSRF_COOKIE_PATH"] == "/"
