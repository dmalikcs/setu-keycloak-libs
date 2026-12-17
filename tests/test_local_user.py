from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from django.core.exceptions import ImproperlyConfigured

from setu_keycloak.claims import KeycloakUser
from setu_keycloak.local_user import get_local_user


def test_get_local_user_returns_none_without_a_configured_resolver():
    request = SimpleNamespace(user=KeycloakUser({"sub": "user-123"}))

    with patch(
        "setu_keycloak.local_user.settings", new=SimpleNamespace()
    ):
        assert get_local_user(request) is None


def test_get_local_user_resolves_and_caches_the_result_per_request():
    principal = KeycloakUser({"sub": "user-123"})
    request = SimpleNamespace(user=principal)
    local_user = object()
    resolver = Mock(return_value=local_user)

    with patch(
        "setu_keycloak.local_user.settings",
        new=SimpleNamespace(KEYCLOAK_LOCAL_USER_RESOLVER=resolver),
    ):
        assert get_local_user(request) is local_user
        assert get_local_user(request) is local_user

        another_request = SimpleNamespace(user=principal)
        assert get_local_user(another_request) is local_user

    assert resolver.call_count == 2
    resolver.assert_called_with(principal)


def test_get_local_user_caches_missing_links_and_ignores_non_keycloak_users():
    resolver = Mock(return_value=None)
    request = SimpleNamespace(user=KeycloakUser({"sub": "user-123"}))

    with patch(
        "setu_keycloak.local_user.settings",
        new=SimpleNamespace(KEYCLOAK_LOCAL_USER_RESOLVER=resolver),
    ):
        assert get_local_user(request) is None
        assert get_local_user(request) is None

    resolver.assert_called_once_with(request.user)

    anonymous_request = SimpleNamespace(user=SimpleNamespace(is_authenticated=False))
    with patch(
        "setu_keycloak.local_user.settings",
        new=SimpleNamespace(KEYCLOAK_LOCAL_USER_RESOLVER=resolver),
    ):
        assert get_local_user(anonymous_request) is None


def test_get_local_user_does_not_resolve_when_the_principal_has_no_subject():
    resolver = Mock()
    request = SimpleNamespace(
        user=KeycloakUser(
            {"email": "user@example.test", "preferred_username": "user"}
        )
    )

    with patch(
        "setu_keycloak.local_user.settings",
        new=SimpleNamespace(KEYCLOAK_LOCAL_USER_RESOLVER=resolver),
    ):
        assert get_local_user(request) is None

    resolver.assert_not_called()


def test_get_local_user_imports_a_dotted_resolver_setting():
    request = SimpleNamespace(user=KeycloakUser({"sub": "user-123"}))
    local_user = object()
    resolver = Mock(return_value=local_user)
    resolver_path = "accounts.resolvers.resolve_keycloak_user"

    with (
        patch(
            "setu_keycloak.local_user.settings",
            new=SimpleNamespace(KEYCLOAK_LOCAL_USER_RESOLVER=resolver_path),
        ),
        patch(
            "setu_keycloak.local_user.import_string",
            return_value=resolver,
        ) as import_string,
    ):
        assert get_local_user(request) is local_user

    import_string.assert_called_once_with(resolver_path)
    resolver.assert_called_once_with(request.user)


def test_get_local_user_rejects_an_invalid_resolver_setting():
    request = SimpleNamespace(user=KeycloakUser({"sub": "user-123"}))

    with patch(
        "setu_keycloak.local_user.settings",
        new=SimpleNamespace(KEYCLOAK_LOCAL_USER_RESOLVER=object()),
    ):
        with pytest.raises(
            ImproperlyConfigured, match="KEYCLOAK_LOCAL_USER_RESOLVER"
        ):
            get_local_user(request)
