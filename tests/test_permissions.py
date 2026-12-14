from types import SimpleNamespace

from setu_keycloak.claims import KeycloakUser
from setu_keycloak.permissions import IsKeycloakAuthenticated


def test_is_keycloak_authenticated_allows_keycloak_user():
    request = SimpleNamespace(user=KeycloakUser({"sub": "user-123"}))

    assert IsKeycloakAuthenticated().has_permission(request, None)


def test_is_keycloak_authenticated_denies_anonymous_user():
    request = SimpleNamespace(user=SimpleNamespace(is_authenticated=False))

    assert not IsKeycloakAuthenticated().has_permission(request, None)


def test_is_keycloak_authenticated_denies_non_keycloak_authenticated_user():
    request = SimpleNamespace(user=SimpleNamespace(is_authenticated=True))

    assert not IsKeycloakAuthenticated().has_permission(request, None)
