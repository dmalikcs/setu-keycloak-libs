"""Configuration loading and validation for the Keycloak integrations."""

import os
from typing import Any
from urllib.parse import quote, urlsplit

from django.core.exceptions import ImproperlyConfigured


REQUIRED_ENV_VARS = (
    "KEYCLOAK_CLIENT_SECRET",
    "KEYCLOAK_CLIENT_ID",
    "KEYCLOAK_REALM",
    "KEYCLOAK_SERVER_URL",
    "KEYCLOAK_INTERNAL_URL",
    "KEYCLOAK_AUDIENCE",
)


def _load_required_environment() -> dict[str, str]:
    values = {name: os.environ.get(name, "") for name in REQUIRED_ENV_VARS}
    missing = [name for name, value in values.items() if not value.strip()]
    if missing:
        raise ImproperlyConfigured(
            "The following environment variables must be set to configure "
            f"setu_keycloak: {', '.join(missing)}."
        )
    return {name: value.strip() for name, value in values.items()}


def _validated_base_url(name: str, value: str) -> str:
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        parsed.port
    except ValueError as exc:
        raise ImproperlyConfigured(
            f"{name} must be a valid absolute HTTP or HTTPS URL."
        ) from exc

    if (
        parsed.scheme not in {"http", "https"}
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or any(character.isspace() for character in value)
    ):
        raise ImproperlyConfigured(
            f"{name} must be a valid absolute HTTP or HTTPS URL."
        )

    return value.rstrip("/")


def _validated_issuer(value: str) -> str:
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        parsed.port
    except ValueError as exc:
        raise ImproperlyConfigured(
            "KEYCLOAK_ISSUER must be a valid absolute HTTP or HTTPS issuer URL."
        ) from exc

    if (
        parsed.scheme not in {"http", "https"}
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or not parsed.path
        or parsed.query
        or parsed.fragment
        or any(character.isspace() for character in value)
    ):
        raise ImproperlyConfigured(
            "KEYCLOAK_ISSUER must be a valid absolute HTTP or HTTPS issuer URL."
        )

    return value


def build_keycloak_settings(
    *,
    api_client_id: str | None = None,
    api_issuer: str | None = None,
) -> dict[str, Any]:
    """Load required Keycloak environment and build Django provider settings."""
    required = _load_required_environment()
    client_secret = required["KEYCLOAK_CLIENT_SECRET"]
    client_id = required["KEYCLOAK_CLIENT_ID"]
    realm = required["KEYCLOAK_REALM"]
    audience = required["KEYCLOAK_AUDIENCE"]
    server_url = _validated_base_url(
        "KEYCLOAK_SERVER_URL", required["KEYCLOAK_SERVER_URL"]
    )
    internal_url = _validated_base_url(
        "KEYCLOAK_INTERNAL_URL", required["KEYCLOAK_INTERNAL_URL"]
    )

    if any(character.isspace() for character in client_id):
        raise ImproperlyConfigured("KEYCLOAK_CLIENT_ID must not contain whitespace.")
    if any(character.isspace() for character in audience):
        raise ImproperlyConfigured("KEYCLOAK_AUDIENCE must not contain whitespace.")
    if any(character in realm for character in ("/", "?", "#")) or any(
        character.isspace() for character in realm
    ):
        raise ImproperlyConfigured(
            "KEYCLOAK_REALM must be a single realm name without whitespace."
        )

    realm_path = quote(realm, safe="")
    realm_url = f"{server_url}/realms/{realm_path}"
    issuer_override = os.environ.get("KEYCLOAK_ISSUER", "").strip()
    issuer = _validated_issuer(issuer_override or realm_url)
    configured_api_issuer = _validated_issuer(
        issuer if api_issuer is None else api_issuer
    )
    configured_api_client_id = (
        api_client_id
        if api_client_id is not None
        else os.environ.get("KEYCLOAK_API_CLIENT_ID", client_id)
    ).strip()
    if not configured_api_client_id or any(
        character.isspace() for character in configured_api_client_id
    ):
        raise ImproperlyConfigured(
            "KEYCLOAK_API_CLIENT_ID must be a non-empty client ID without whitespace."
        )
    optional_settings: dict[str, Any] = {}

    if "KEYCLOAK_ALGORITHMS" in os.environ:
        algorithms = [
            algorithm.strip()
            for algorithm in os.environ["KEYCLOAK_ALGORITHMS"].split(",")
            if algorithm.strip()
        ]
        if not algorithms:
            raise ImproperlyConfigured("KEYCLOAK_ALGORITHMS must not be empty.")
        optional_settings["KEYCLOAK_ALGORITHMS"] = algorithms

    if "KEYCLOAK_JWKS_CACHE_TTL" in os.environ:
        try:
            cache_ttl = int(os.environ["KEYCLOAK_JWKS_CACHE_TTL"])
        except ValueError as exc:
            raise ImproperlyConfigured(
                "KEYCLOAK_JWKS_CACHE_TTL must be a positive integer."
            ) from exc
        if cache_ttl < 1:
            raise ImproperlyConfigured(
                "KEYCLOAK_JWKS_CACHE_TTL must be a positive integer."
            )
        optional_settings["KEYCLOAK_JWKS_CACHE_TTL"] = cache_ttl

    return {
        "KEYCLOAK_URL": server_url,
        "KEYCLOAK_SERVER_URL": server_url,
        "KEYCLOAK_INTERNAL_URL": internal_url,
        "KEYCLOAK_ISSUER": issuer,
        "KEYCLOAK_API_ISSUER": configured_api_issuer,
        "KEYCLOAK_REALM": realm,
        "KEYCLOAK_CLIENT_ID": client_id,
        "KEYCLOAK_CLIENT_SECRET": client_secret,
        "KEYCLOAK_API_CLIENT_ID": configured_api_client_id,
        "KEYCLOAK_AUDIENCE": audience,
        "SOCIALACCOUNT_PROVIDERS": {
            "openid_connect": {
                "APPS": [
                    {
                        "provider_id": "keycloak",
                        "name": "Keycloak",
                        "client_id": client_id,
                        "secret": client_secret,
                        "settings": {
                            "server_url": f"{internal_url}/realms/{realm_path}",
                            "fetch_userinfo": False,
                            "openid_configuration_overrides": {
                                "issuer": issuer,
                                "authorization_endpoint": (
                                    f"{realm_url}/protocol/openid-connect/auth"
                                ),
                                "end_session_endpoint": (
                                    f"{realm_url}/protocol/openid-connect/logout"
                                ),
                            },
                        },
                    }
                ]
            }
        },
        **optional_settings,
    }
