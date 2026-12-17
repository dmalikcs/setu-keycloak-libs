"""Django REST Framework permissions for Keycloak-authenticated requests."""

from collections.abc import Mapping

from django.conf import settings
from rest_framework.permissions import BasePermission

from setu_keycloak.claims import KeycloakUser


def _has_api_client_role(request, role: str) -> bool:
    if not settings.configured or not isinstance(request.user, KeycloakUser):
        return False

    api_client_id = getattr(settings, "KEYCLOAK_API_CLIENT_ID", None)
    if not api_client_id or not role:
        return False

    return request.user.has_client_role(api_client_id, role)


class IsKeycloakAuthenticated(BasePermission):
    """Allow requests authenticated by ``KeycloakAuthentication`` only."""

    def has_permission(self, request, view) -> bool:
        return isinstance(request.user, KeycloakUser)


class IsKeycloakStaffOrSuperuser(BasePermission):
    """Compatibility alias for the configured, service-specific API role check."""

    def has_permission(self, request, view) -> bool:
        return IsKeycloakApiUser().has_permission(request, view)


class IsKeycloakApiUser(BasePermission):
    """Require the configured API-user role on this service's API client."""

    def has_permission(self, request, view) -> bool:
        api_user_role = getattr(settings, "KEYCLOAK_API_USER_ROLE", "API_USER")
        return _has_api_client_role(
            request, api_user_role.strip() if isinstance(api_user_role, str) else ""
        )


class HasKeycloakRole(BasePermission):
    """Require a configured role on this service's API client.

    Roles may be supplied to the permission constructor or through the view's
    ``required_keycloak_role`` attribute.
    """

    def __init__(self, roles: str | list[str] | None = None):
        self.required_roles = (
            [roles] if isinstance(roles, str) else list(roles or [])
        )

    def has_permission(self, request, view) -> bool:
        if not isinstance(request.user, KeycloakUser):
            return False
        if not settings.configured:
            return False

        roles = self.required_roles
        if not roles:
            method_roles = getattr(view, "required_keycloak_roles_by_method", None)
            if method_roles is not None:
                if not isinstance(method_roles, Mapping):
                    return False
                method = getattr(request, "method", "")
                if method == "HEAD" and "HEAD" not in method_roles:
                    method = "GET"
                role = method_roles.get(method)
                if not isinstance(role, str) or not role.strip():
                    return False
                roles = [role.strip()]
            else:
                role = getattr(view, "required_keycloak_role", None)
                if not isinstance(role, str) or not role.strip():
                    return False
                roles = [role.strip()]

        if not getattr(settings, "KEYCLOAK_API_CLIENT_ID", None):
            return False

        return any(_has_api_client_role(request, role) for role in roles)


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
