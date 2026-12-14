import os
import subprocess
import sys


def test_installing_django_app_entry_configures_allauth():
    code = """
from django.conf import settings
settings.configure(
    SECRET_KEY="test-key",
    KEYCLOAK_ALGORITHMS=["HS256"],
    INSTALLED_APPS=[
        "django.contrib.auth",
        "django.contrib.contenttypes",
        "setu_keycloak",
    ],
    MIDDLEWARE=[],
    REST_FRAMEWORK={
        "DEFAULT_AUTHENTICATION_CLASSES": [
            "rest_framework.authentication.SessionAuthentication"
        ]
    },
    ROOT_URLCONF="setu_keycloak.django_allauth.urls",
    DATABASES={
        "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}
    },
)
from rest_framework.authentication import SessionAuthentication
from rest_framework.settings import api_settings
assert api_settings.DEFAULT_AUTHENTICATION_CLASSES == [SessionAuthentication]
import django
django.setup()
from django.apps import apps
from django.urls import resolve
from rest_framework.test import APIRequestFactory
from types import SimpleNamespace
from unittest.mock import patch
from allauth.core.exceptions import ImmediateHttpResponse
from django.http import HttpResponseForbidden
import jwt
from setu_keycloak.authentication import KeycloakAuthentication
from setu_keycloak.django_allauth.adapters import (
    KeycloakSocialAdapter,
    NoLocalSignupAccountAdapter,
)
assert apps.is_installed("allauth")
assert apps.is_installed("allauth.account")
assert apps.is_installed("allauth.socialaccount")
assert "allauth.account.middleware.AccountMiddleware" in settings.MIDDLEWARE
assert settings.KEYCLOAK_CLIENT_ID == "test-client"
assert settings.KEYCLOAK_REALM == "test-realm"
assert settings.KEYCLOAK_INTERNAL_URL == "http://keycloak:8080"
assert (
    settings.SOCIALACCOUNT_PROVIDERS["openid_connect"]["APPS"][0]["client_id"]
    == "test-client"
)
assert resolve("/admin/login/").func.__name__ == "admin_login_redirect"
assert resolve("/admin/logout/").url_name == "keycloak_logout"
assert resolve("/accounts/login/").url_name == "account_login"
assert settings.ACCOUNT_ADAPTER.endswith("NoLocalSignupAccountAdapter")
assert settings.SOCIALACCOUNT_ADAPTER.endswith("KeycloakSocialAdapter")
assert settings.REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"] == [
    "setu_keycloak.authentication.KeycloakAuthentication",
    "rest_framework.authentication.SessionAuthentication",
]
assert api_settings.DEFAULT_AUTHENTICATION_CLASSES == [
    KeycloakAuthentication,
    SessionAuthentication,
]
token = jwt.encode(
    {
        "sub": "user-123",
        "preferred_username": "test-user",
        "realm_access": {"roles": ["staff"]},
    },
    settings.KEYCLOAK_CLIENT_SECRET,
    algorithm="HS256",
)
request = APIRequestFactory().get("/", HTTP_AUTHORIZATION=f"Bearer {token}")
user, returned_token = KeycloakAuthentication().authenticate(request)
assert user.username == "test-user"
assert user.has_role("staff")
assert returned_token == token

KeycloakAuthentication._jwks_client = None
KeycloakAuthentication._jwks_client_url = None
with patch("setu_keycloak.authentication.PyJWKClient") as jwks_client:
    KeycloakAuthentication.get_jwks_client()
    assert jwks_client.call_args.args[0] == (
        "http://keycloak:8080/realms/test-realm/"
        "protocol/openid-connect/certs"
    )

assert NoLocalSignupAccountAdapter().is_open_for_signup(None) is False

adapter = KeycloakSocialAdapter()
staff_user = SimpleNamespace(pk=None, is_staff=False, is_superuser=False)
staff_login = SimpleNamespace(
    account=SimpleNamespace(
        extra_data={"userinfo": {"realm_access": {"roles": ["staff"]}}}
    ),
    user=staff_user,
)
assert adapter.is_open_for_signup(None, staff_login)
adapter.pre_social_login(None, staff_login)
assert staff_user.is_staff is True
assert staff_user.is_superuser is False

admin_user = SimpleNamespace(pk=None, is_staff=False, is_superuser=False)
admin_login = SimpleNamespace(
    account=SimpleNamespace(
        extra_data={"id_token": {"realm_access": {"roles": ["admin"]}}}
    ),
    user=admin_user,
)
adapter.pre_social_login(None, admin_login)
assert admin_user.is_staff is True
assert admin_user.is_superuser is True

unauthorized_login = SimpleNamespace(
    account=SimpleNamespace(extra_data={"realm_access": {"roles": ["viewer"]}}),
    user=SimpleNamespace(pk=None, is_staff=False, is_superuser=False),
)
assert adapter.is_open_for_signup(None, unauthorized_login) is False
with patch(
    "setu_keycloak.django_allauth.adapters.render",
    return_value=HttpResponseForbidden(),
):
    try:
        adapter.pre_social_login(None, unauthorized_login)
    except ImmediateHttpResponse as response:
        assert response.response.status_code == 403
    else:
        raise AssertionError("non-admin Keycloak role was not rejected")
"""
    environment = {
        **os.environ,
        "KEYCLOAK_CLIENT_ID": "test-client",
        "KEYCLOAK_CLIENT_SECRET": "test-secret",
        "KEYCLOAK_REALM": "test-realm",
        "KEYCLOAK_SERVER_URL": "https://login.example.test",
        "KEYCLOAK_INTERNAL_URL": "http://keycloak:8080",
        "KEYCLOAK_STAFF_ROLES": "staff",
        "KEYCLOAK_SUPERUSER_ROLES": "admin,superuser",
    }

    subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        capture_output=True,
        text=True,
        env=environment,
        timeout=30,
    )
