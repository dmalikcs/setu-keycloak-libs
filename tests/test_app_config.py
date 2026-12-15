import os
import subprocess
import sys


def test_installing_django_app_entry_configures_allauth():
    code = """
from django.conf import settings
settings.configure(
    SECRET_KEY="test-key",
    KEYCLOAK_ALGORITHMS=["HS256"],
    KEYCLOAK_API_CLIENT_ID="test-api",
    KEYCLOAK_API_ISSUER="http://127.0.0.1:8080/realms/test-realm",
    KEYCLOAK_API_USER_ROLE="TEST_API_USER",
    INSTALLED_APPS=[
        "django.contrib.auth",
        "django.contrib.contenttypes",
        "setu_keycloak",
    ],
    MIDDLEWARE=[],
    REST_FRAMEWORK={
        "DEFAULT_AUTHENTICATION_CLASSES": [
            "rest_framework.authentication.SessionAuthentication"
        ],
        "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAdminUser"],
    },
    ROOT_URLCONF="setu_keycloak.django_allauth.urls",
    TEMPLATES=[
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "APP_DIRS": True,
            "OPTIONS": {},
        }
    ],
    DATABASES={
        "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}
    },
)
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAdminUser
from rest_framework.settings import api_settings
assert api_settings.DEFAULT_AUTHENTICATION_CLASSES == [SessionAuthentication]
assert api_settings.DEFAULT_PERMISSION_CLASSES == [IsAdminUser]
import django
django.setup()
from django.apps import apps
from django.urls import resolve
from django.template.loader import get_template
from rest_framework.test import APIRequestFactory
from rest_framework.exceptions import AuthenticationFailed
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
assert settings.KEYCLOAK_API_CLIENT_ID == "test-api"
assert settings.KEYCLOAK_API_ISSUER == "http://127.0.0.1:8080/realms/test-realm"
assert settings.KEYCLOAK_API_USER_ROLE == "TEST_API_USER"
assert settings.KEYCLOAK_ISSUER == "https://login.example.test/realms/test-realm"
assert (
    settings.SOCIALACCOUNT_PROVIDERS["openid_connect"]["APPS"][0]["client_id"]
    == "test-client"
)
assert resolve("/admin/login/").func.__name__ == "admin_login_redirect"
assert resolve("/admin/logout/").url_name == "keycloak_logout"
assert resolve("/accounts/login/").url_name == "account_login"
assert settings.ACCOUNT_ADAPTER.endswith("NoLocalSignupAccountAdapter")
assert settings.SOCIALACCOUNT_ADAPTER.endswith("KeycloakSocialAdapter")
denial_template = get_template("setu_keycloak/access_denied.html")
assert "not authorised to use this admin site" in denial_template.template.source
assert settings.REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"] == [
    "setu_keycloak.authentication.KeycloakAuthentication",
    "rest_framework.authentication.SessionAuthentication",
]
assert settings.REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"] == [
    "setu_keycloak.permissions.IsKeycloakApiUser",
    "rest_framework.permissions.IsAdminUser",
]
assert api_settings.DEFAULT_AUTHENTICATION_CLASSES == [
    KeycloakAuthentication,
    SessionAuthentication,
]
from setu_keycloak.permissions import IsKeycloakApiUser
assert api_settings.DEFAULT_PERMISSION_CLASSES == [IsKeycloakApiUser, IsAdminUser]
token = jwt.encode(
    {
        "sub": "user-123",
        "preferred_username": "test-user",
        "realm_access": {"roles": ["staff"]},
        "iss": settings.KEYCLOAK_API_ISSUER,
        "aud": settings.KEYCLOAK_AUDIENCE,
        "resource_access": {"test-api": {"roles": ["TEST_API_USER"]}},
    },
    settings.KEYCLOAK_CLIENT_SECRET,
    algorithm="HS256",
)
request = APIRequestFactory().get("/", HTTP_AUTHORIZATION=f"Bearer {token}")
user, returned_token = KeycloakAuthentication().authenticate(request)
assert user.username == "test-user"
assert user.has_role("staff")
assert user.has_client_role("test-api", "TEST_API_USER")
assert returned_token == token

for invalid_claim in ({"iss": "https://wrong.example/realm"}, {"aud": "other-api"}):
    invalid_payload = {
        "sub": "user-123",
        "iss": settings.KEYCLOAK_API_ISSUER,
        "aud": settings.KEYCLOAK_AUDIENCE,
        **invalid_claim,
    }
    invalid_token = jwt.encode(
        invalid_payload,
        settings.KEYCLOAK_CLIENT_SECRET,
        algorithm="HS256",
    )
    invalid_request = APIRequestFactory().get(
        "/", HTTP_AUTHORIZATION=f"Bearer {invalid_token}"
    )
    try:
        KeycloakAuthentication().authenticate(invalid_request)
    except AuthenticationFailed:
        pass
    else:
        raise AssertionError("incorrect issuer or audience was accepted")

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
        extra_data={
            "userinfo": {
                "resource_access": {
                    "test-client": {"roles": ["django-admin-staff"]}
                }
            }
        }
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
        extra_data={
            "id_token": {
                "resource_access": {
                    "test-client": {"roles": ["django-admin-superuser"]}
                }
            }
        }
    ),
    user=admin_user,
)
adapter.pre_social_login(None, admin_login)
assert admin_user.is_staff is True
assert admin_user.is_superuser is True

unauthorized_login = SimpleNamespace(
    account=SimpleNamespace(
        extra_data={
            "resource_access": {
                "test-client": {"roles": ["viewer"]},
            }
        }
    ),
    user=SimpleNamespace(pk=None, is_staff=False, is_superuser=False),
)
assert adapter.is_open_for_signup(None, unauthorized_login) is False
realm_staff_login = SimpleNamespace(
    account=SimpleNamespace(extra_data={"realm_access": {"roles": ["staff"]}}),
    user=SimpleNamespace(pk=None, is_staff=False, is_superuser=False),
)
assert adapter.is_open_for_signup(None, realm_staff_login) is False
other_client_login = SimpleNamespace(
    account=SimpleNamespace(
        extra_data={
            "resource_access": {
                "another-service": {"roles": ["django-admin-superuser"]}
            }
        }
    ),
    user=SimpleNamespace(pk=None, is_staff=False, is_superuser=False),
)
assert adapter.is_open_for_signup(None, other_client_login) is False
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
        "KEYCLOAK_API_CLIENT_ID": "environment-api",
        "KEYCLOAK_AUDIENCE": "test-api",
        "KEYCLOAK_DJANGO_ADMIN_STAFF_ROLES": "django-admin-staff",
        "KEYCLOAK_DJANGO_ADMIN_SUPERUSER_ROLES": "django-admin-superuser",
    }

    subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        capture_output=True,
        text=True,
        env=environment,
        timeout=30,
    )
