import pytest
from django.core.exceptions import ImproperlyConfigured

from setu_keycloak.conf import REQUIRED_ENV_VARS, build_keycloak_settings


@pytest.fixture
def keycloak_environment(monkeypatch):
    values = {
        "KEYCLOAK_CLIENT_SECRET": "test-client-secret",
        "KEYCLOAK_CLIENT_ID": "iot-service",
        "KEYCLOAK_REALM": "swachh",
        "KEYCLOAK_SERVER_URL": "https://login.example.test/",
        "KEYCLOAK_INTERNAL_URL": "http://keycloak:8080/",
        "KEYCLOAK_AUDIENCE": "iot-service",
    }
    optional_names = (
        "KEYCLOAK_ALGORITHMS",
        "KEYCLOAK_ISSUER",
        "KEYCLOAK_API_ISSUER",
        "KEYCLOAK_API_CLIENT_ID",
        "KEYCLOAK_JWKS_CACHE_TTL",
    )
    for name in (*REQUIRED_ENV_VARS, *optional_names):
        monkeypatch.delenv(name, raising=False)
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return values


def test_build_keycloak_settings_uses_required_environment(keycloak_environment):
    settings = build_keycloak_settings()
    provider = settings["SOCIALACCOUNT_PROVIDERS"]["openid_connect"]["APPS"][0]

    assert settings["KEYCLOAK_URL"] == "https://login.example.test"
    assert settings["KEYCLOAK_INTERNAL_URL"] == "http://keycloak:8080"
    assert settings["KEYCLOAK_REALM"] == "swachh"
    assert settings["KEYCLOAK_CLIENT_ID"] == "iot-service"
    assert settings["KEYCLOAK_CLIENT_SECRET"] == "test-client-secret"
    assert settings["KEYCLOAK_API_CLIENT_ID"] == "iot-service"
    assert settings["KEYCLOAK_AUDIENCE"] == "iot-service"
    assert settings["KEYCLOAK_ISSUER"] == "https://login.example.test/realms/swachh"
    assert settings["KEYCLOAK_API_ISSUER"] == settings["KEYCLOAK_ISSUER"]
    assert provider["settings"]["server_url"] == "http://keycloak:8080/realms/swachh"
    assert provider["settings"]["openid_configuration_overrides"]["issuer"] == settings[
        "KEYCLOAK_ISSUER"
    ]
    assert "KEYCLOAK_ALGORITHMS" not in settings
    assert "KEYCLOAK_JWKS_CACHE_TTL" not in settings


def test_build_keycloak_settings_accepts_explicit_issuer_and_api_client_id(
    monkeypatch, keycloak_environment
):
    monkeypatch.setenv(
        "KEYCLOAK_ISSUER", "http://127.0.0.1:8080/realms/swachh"
    )
    monkeypatch.setenv("KEYCLOAK_API_CLIENT_ID", "setu-iot-ms")

    settings = build_keycloak_settings()

    assert settings["KEYCLOAK_ISSUER"] == "http://127.0.0.1:8080/realms/swachh"
    assert settings["KEYCLOAK_API_ISSUER"] == settings["KEYCLOAK_ISSUER"]
    assert settings["KEYCLOAK_API_CLIENT_ID"] == "setu-iot-ms"


def test_project_api_client_id_overrides_environment(monkeypatch, keycloak_environment):
    monkeypatch.setenv("KEYCLOAK_API_CLIENT_ID", "environment-api")

    settings = build_keycloak_settings(api_client_id="project-api")

    assert settings["KEYCLOAK_API_CLIENT_ID"] == "project-api"


def test_project_api_issuer_overrides_admin_issuer(keycloak_environment):
    settings = build_keycloak_settings(
        api_issuer="http://127.0.0.1:8080/realms/swachh"
    )

    assert settings["KEYCLOAK_ISSUER"] == "https://login.example.test/realms/swachh"
    assert settings["KEYCLOAK_API_ISSUER"] == (
        "http://127.0.0.1:8080/realms/swachh"
    )


def test_project_api_issuer_rejects_invalid_value(keycloak_environment):
    with pytest.raises(ImproperlyConfigured, match="KEYCLOAK_API_ISSUER"):
        build_keycloak_settings(api_issuer="")


def test_admin_only_settings_do_not_require_api_audience(
    monkeypatch, keycloak_environment
):
    monkeypatch.delenv("KEYCLOAK_AUDIENCE")

    settings = build_keycloak_settings(api_enabled=False)

    assert "SOCIALACCOUNT_PROVIDERS" in settings
    assert "KEYCLOAK_CLIENT_ID" in settings
    assert "KEYCLOAK_AUDIENCE" not in settings
    assert "KEYCLOAK_API_ISSUER" not in settings


def test_api_only_settings_do_not_require_admin_credentials(
    monkeypatch, keycloak_environment
):
    for name in (
        "KEYCLOAK_CLIENT_SECRET",
        "KEYCLOAK_CLIENT_ID",
        "KEYCLOAK_SERVER_URL",
    ):
        monkeypatch.delenv(name)

    settings = build_keycloak_settings(
        api_client_id="service-api",
        api_issuer="http://127.0.0.1:8080/realms/swachh",
        admin_enabled=False,
    )

    assert settings["KEYCLOAK_API_CLIENT_ID"] == "service-api"
    assert settings["KEYCLOAK_API_ISSUER"] == (
        "http://127.0.0.1:8080/realms/swachh"
    )
    assert "KEYCLOAK_CLIENT_ID" not in settings
    assert "KEYCLOAK_CLIENT_SECRET" not in settings
    assert "KEYCLOAK_SERVER_URL" not in settings
    assert "SOCIALACCOUNT_PROVIDERS" not in settings


def test_disabled_integrations_require_no_keycloak_environment(monkeypatch):
    for name in REQUIRED_ENV_VARS:
        monkeypatch.delenv(name, raising=False)

    assert build_keycloak_settings(admin_enabled=False, api_enabled=False) == {}


@pytest.mark.parametrize("missing_name", REQUIRED_ENV_VARS)
def test_build_keycloak_settings_requires_every_required_environment_value(
    monkeypatch, keycloak_environment, missing_name
):
    monkeypatch.delenv(missing_name)

    with pytest.raises(ImproperlyConfigured, match=missing_name):
        build_keycloak_settings()


def test_build_keycloak_settings_reports_all_missing_values_in_one_pass(
    monkeypatch, keycloak_environment
):
    missing_names = (
        "KEYCLOAK_CLIENT_SECRET",
        "KEYCLOAK_REALM",
        "KEYCLOAK_INTERNAL_URL",
    )
    for name in missing_names:
        monkeypatch.delenv(name)

    with pytest.raises(ImproperlyConfigured) as error:
        build_keycloak_settings()

    for name in missing_names:
        assert name in str(error.value)


@pytest.mark.parametrize(
    "name,value",
    [
        ("KEYCLOAK_SERVER_URL", "localhost:8080"),
        ("KEYCLOAK_SERVER_URL", "ftp://login.example.test"),
        ("KEYCLOAK_INTERNAL_URL", "http://"),
        ("KEYCLOAK_INTERNAL_URL", "http://login.example.test/path?query=1"),
        ("KEYCLOAK_CLIENT_ID", "client id"),
        ("KEYCLOAK_AUDIENCE", "audience with spaces"),
        ("KEYCLOAK_API_CLIENT_ID", "client id"),
        ("KEYCLOAK_ISSUER", "ftp://login.example.test/issuer"),
        ("KEYCLOAK_REALM", "realm/path"),
        ("KEYCLOAK_REALM", "realm name"),
        ("KEYCLOAK_CLIENT_SECRET", "   "),
    ],
)
def test_build_keycloak_settings_rejects_invalid_values(
    monkeypatch, keycloak_environment, name, value
):
    monkeypatch.setenv(name, value)

    with pytest.raises(ImproperlyConfigured, match=name):
        build_keycloak_settings()
