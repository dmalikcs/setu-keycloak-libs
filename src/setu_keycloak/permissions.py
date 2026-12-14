"""Django REST Framework permissions for Keycloak-authenticated requests."""

from django.conf import settings
from rest_framework.permissions import BasePermission

from setu_keycloak.claims import KeycloakUser


def _configured_roles(setting_name: str, defaults: set[str]) -> set[str]:
    if not settings.configured:
        return defaults

    roles = getattr(settings, setting_name, defaults)
    if isinstance(roles, str):
        return {role.strip() for role in roles.split(",") if role.strip()}
    return set(roles)


class IsKeycloakAuthenticated(BasePermission):
    """Allow requests authenticated by ``KeycloakAuthentication`` only."""

    def has_permission(self, request, view) -> bool:
        return isinstance(request.user, KeycloakUser)


class IsKeycloakStaffOrSuperuser(BasePermission):
    """Compatibility alias for the configured, service-specific API role check."""

    def has_permission(self, request, view) -> bool:
        return IsKeycloakApiUser().has_permission(request, view)


class IsKeycloakApiUser(BasePermission):
    """Allow Keycloak users holding an allowed role on this service's API client."""

    def has_permission(self, request, view) -> bool:
        if not isinstance(request.user, KeycloakUser):
            return False
        if not settings.configured:
            return False

        api_client_id = getattr(settings, "KEYCLOAK_API_CLIENT_ID", None)
        if not api_client_id:
            return False

        allowed_roles = _configured_roles(
            "KEYCLOAK_API_ALLOWED_ROLES", {"api-user", "api-admin"}
        )
        return any(
            request.user.has_client_role(api_client_id, role)
            for role in allowed_roles
        )


class HasKeycloakRole(BasePermission):
    """Require at least one role on this service's configured API client."""

    def __init__(self, roles: str | list[str] | None = None):
        self.required_roles = (
            [roles] if isinstance(roles, str) else list(roles or [])
        )

    def has_permission(self, request, view) -> bool:
        if not isinstance(request.user, KeycloakUser):
            return False
        if not settings.configured:
            return False
        if not self.required_roles:
            return True

        api_client_id = getattr(settings, "KEYCLOAK_API_CLIENT_ID", None)
        if not api_client_id:
            return False

        return any(
            request.user.has_client_role(api_client_id, role)
            for role in self.required_roles
        )


class HasKeycloakScope(BasePermission):
    """Require all configured OIDC scopes in the Keycloak access token."""

    def __init__(self, scopes: str | list[str] | None = None):
        self.required_scopes = (
            [scopes] if isinstance(scopes, str) else list(scopes or [])
        )

    def has_permission(self, request, view) -> bool:
        if not isinstance(request.user, KeycloakUser):
            return False
        if not self.required_scopes:
            return True

        return all(
            request.user.has_scope(scope) for scope in self.required_scopes
        )
