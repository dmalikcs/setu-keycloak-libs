"""Django REST Framework permissions for Keycloak-authenticated requests."""

from rest_framework.permissions import BasePermission

from setu_keycloak.claims import KeycloakUser


class IsKeycloakAuthenticated(BasePermission):
    """Allow requests authenticated by ``KeycloakAuthentication`` only."""

    def has_permission(self, request, view) -> bool:
        return isinstance(request.user, KeycloakUser)
