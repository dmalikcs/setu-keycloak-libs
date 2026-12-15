"""Configuration loading and validation for the Keycloak integrations."""

import os
from typing import Any
from urllib.parse import quote, urlsplit

from django.core.exceptions import ImproperlyConfigured


ADMIN_REQUIRED_ENV_VARS = (
    "KEYCLOAK_CLIENT_SECRET",
    "KEYCLOAK_CLIENT_ID",
    "KEYCLOAK_REALM",
    "KEYCLOAK_SERVER_URL",
    "KEYCLOAK_INTERNAL_URL",
)

API_REQUIRED_ENV_VARS = (
    "KEYCLOAK_REALM",
    "KEYCLOAK_INTERNAL_URL",
    "KEYCLOAK_AUDIENCE",
)

REQUIRED_ENV_VARS = tuple(
    dict.fromkeys((*ADMIN_REQUIRED_ENV_VARS, *API_REQUIRED_ENV_VARS))
)


def _load_required_environment(
    names: tuple[str, ...] = REQUIRED_ENV_VARS,
) -> dict[str, str]:
    values = {name: os.environ.get(name, "") for name in names}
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


def _validated_issuer(value: str, name: str = "KEYCLOAK_ISSUER") -> str:
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        parsed.port
    except ValueError as exc:
        raise ImproperlyConfigured(
            f"{name} must be a valid absolute HTTP or HTTPS issuer URL."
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
            f"{name} must be a valid absolute HTTP or HTTPS issuer URL."
        )

    return value


def build_keycloak_settings(
    *,
    api_client_id: str | None = None,
    api_issuer: str | None = None,
    admin_enabled: bool = True,
    api_enabled: bool = True,
) -> dict[str, Any]:
    """Build settings for the enabled Keycloak integrations."""
    if not admin_enabled and not api_enabled:
        return {}

    required_names = tuple(
        dict.fromkeys(
            (
                *(ADMIN_REQUIRED_ENV_VARS if admin_enabled else ()),
                *(API_REQUIRED_ENV_VARS if api_enabled else ()),
            )
        )
    )
    required = _load_required_environment(required_names)
    realm = required["KEYCLOAK_REALM"]

    if any(character in realm for character in ("/", "?", "#")) or any(
        character.isspace() for character in realm
    ):
        raise ImproperlyConfigured(
            "KEYCLOAK_REALM must be a single realm name without whitespace."
        )

    realm_path = quote(realm, safe="")
    configured: dict[str, Any] = {}
    internal_url = _validated_base_url(
        "KEYCLOAK_INTERNAL_URL", required["KEYCLOAK_INTERNAL_URL"]
    )
    configured["KEYCLOAK_INTERNAL_URL"] = internal_url
    configured["KEYCLOAK_REALM"] = realm

    if admin_enabled:
        client_secret = required["KEYCLOAK_CLIENT_SECRET"]
        client_id = required["KEYCLOAK_CLIENT_ID"]
        server_url = _validated_base_url(
            "KEYCLOAK_SERVER_URL", required["KEYCLOAK_SERVER_URL"]
        )
        if any(character.isspace() for character in client_id):
            raise ImproperlyConfigured(
                "KEYCLOAK_CLIENT_ID must not contain whitespace."
            )

        realm_url = f"{server_url}/realms/{realm_path}"
        issuer_override = os.environ.get("KEYCLOAK_ISSUER", "").strip()
        issuer = _validated_issuer(issuer_override or realm_url)
        configured.update(
            {
                "KEYCLOAK_URL": server_url,
                "KEYCLOAK_SERVER_URL": server_url,
                "KEYCLOAK_ISSUER": issuer,
                "KEYCLOAK_CLIENT_ID": client_id,
                "KEYCLOAK_CLIENT_SECRET": client_secret,
                "SOCIALACCOUNT_PROVIDERS": {
                    "openid_connect": {
                        "APPS": [
                            {
                                "provider_id": "keycloak",
                                "name": "Keycloak",
                                "client_id": client_id,
                                "secret": client_secret,
                                "settings": {
                                    "server_url": (
                                        f"{internal_url}/realms/{realm_path}"
                                    ),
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
            }
        )

    if api_enabled:
        audience = required["KEYCLOAK_AUDIENCE"]
        if any(character.isspace() for character in audience):
            raise ImproperlyConfigured(
                "KEYCLOAK_AUDIENCE must not contain whitespace."
            )

        configured_api_client_id = (
            api_client_id
            if api_client_id is not None
            else os.environ.get(
                "KEYCLOAK_API_CLIENT_ID",
                os.environ.get("KEYCLOAK_CLIENT_ID", ""),
            )
        ).strip()
        if not configured_api_client_id or any(
            character.isspace() for character in configured_api_client_id
        ):
            raise ImproperlyConfigured(
                "KEYCLOAK_API_CLIENT_ID must be a non-empty client ID without whitespace."
            )

        if api_issuer is not None:
            configured_api_issuer = _validated_issuer(
                api_issuer, "KEYCLOAK_API_ISSUER"
            )
        else:
            api_issuer_value = os.environ.get("KEYCLOAK_API_ISSUER", "").strip()
            if not api_issuer_value:
                api_issuer_value = os.environ.get("KEYCLOAK_ISSUER", "").strip()
            if not api_issuer_value and admin_enabled:
                api_issuer_value = configured["KEYCLOAK_ISSUER"]
            if not api_issuer_value:
                server_url = os.environ.get("KEYCLOAK_SERVER_URL", "").strip()
                if server_url:
                    api_issuer_value = (
                        f"{_validated_base_url('KEYCLOAK_SERVER_URL', server_url)}"
                        f"/realms/{realm_path}"
                    )
            if not api_issuer_value:
                raise ImproperlyConfigured(
                    "KEYCLOAK_API_ISSUER must be set when API integration is enabled "
                    "and cannot be derived from KEYCLOAK_SERVER_URL."
                )
            configured_api_issuer = _validated_issuer(
                api_issuer_value, "KEYCLOAK_API_ISSUER"
            )

        algorithms: list[str] | None = None
        if "KEYCLOAK_ALGORITHMS" in os.environ:
            algorithms = [
                algorithm.strip()
                for algorithm in os.environ["KEYCLOAK_ALGORITHMS"].split(",")
                if algorithm.strip()
            ]
            if not algorithms:
                raise ImproperlyConfigured("KEYCLOAK_ALGORITHMS must not be empty.")
            configured["KEYCLOAK_ALGORITHMS"] = algorithms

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
            configured["KEYCLOAK_JWKS_CACHE_TTL"] = cache_ttl

        client_secret = os.environ.get("KEYCLOAK_CLIENT_SECRET", "").strip()
        hmac_algorithms = {"HS256", "HS384", "HS512"}
        if algorithms is not None and hmac_algorithms.intersection(algorithms):
            if not client_secret:
                raise ImproperlyConfigured(
                    "KEYCLOAK_CLIENT_SECRET is required for HMAC algorithms."
                )
        if client_secret:
            configured["KEYCLOAK_CLIENT_SECRET"] = client_secret

        configured.update(
            {
                "KEYCLOAK_API_ISSUER": configured_api_issuer,
                "KEYCLOAK_API_CLIENT_ID": configured_api_client_id,
                "KEYCLOAK_AUDIENCE": audience,
            }
        )

    return configured
