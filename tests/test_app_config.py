import os
import subprocess
import sys


def test_installing_django_app_entry_configures_allauth():
    code = """
from django.conf import settings
settings.configure(
    SECRET_KEY="test-key",
    INSTALLED_APPS=[
        "django.contrib.auth",
        "django.contrib.contenttypes",
        "setu_keycloak",
    ],
    MIDDLEWARE=[],
    ROOT_URLCONF="setu_keycloak.django_allauth.urls",
    DATABASES={
        "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}
    },
)
import django
django.setup()
from django.apps import apps
from django.urls import resolve
assert apps.is_installed("allauth")
assert apps.is_installed("allauth.account")
assert apps.is_installed("allauth.socialaccount")
assert "allauth.account.middleware.AccountMiddleware" in settings.MIDDLEWARE
assert settings.KEYCLOAK_CLIENT_ID == "test-client"
assert settings.KEYCLOAK_REALM == "test-realm"
assert (
    settings.SOCIALACCOUNT_PROVIDERS["openid_connect"]["APPS"][0]["client_id"]
    == "test-client"
)
assert resolve("/admin/login/").func.__name__ == "admin_login_redirect"
assert resolve("/admin/logout/").url_name == "keycloak_logout"
assert resolve("/accounts/login/").url_name == "account_login"
"""
    environment = {
        **os.environ,
        "KEYCLOAK_CLIENT_ID": "test-client",
        "KEYCLOAK_CLIENT_SECRET": "test-secret",
        "KEYCLOAK_REALM": "test-realm",
        "KEYCLOAK_SERVER_URL": "https://login.example.test",
        "KEYCLOAK_INTERNAL_URL": "http://keycloak:8080",
    }

    subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        capture_output=True,
        text=True,
        env=environment,
        timeout=30,
    )
