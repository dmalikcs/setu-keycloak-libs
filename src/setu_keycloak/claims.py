"""Keycloak claim parsing and user representation."""

from typing import Any, Dict, Optional, Set


class KeycloakUser:
    """Stateless user representation derived from Keycloak access-token claims."""

    def __init__(self, payload: Dict[str, Any]):
        self.payload = payload
        self.id: str = payload.get("sub", "")
        self.username: str = (
            payload.get("preferred_username") or payload.get("username") or self.id
        )
        self.email: Optional[str] = payload.get("email")
        self.first_name: str = payload.get("given_name", "")
        self.last_name: str = payload.get("family_name", "")

        realm_access = payload.get("realm_access", {})
        realm_roles = set(realm_access.get("roles", []))

        client_roles = set()
        self.client_roles: Dict[str, Set[str]] = {}
        resource_access = payload.get("resource_access", {})
        for client, client_data in resource_access.items():
            roles = set(client_data.get("roles", []))
            self.client_roles[client] = roles
            for role in roles:
                client_roles.add(f"{client}:{role}")
                client_roles.add(role)

        self.roles: Set[str] = realm_roles | client_roles

        raw_scope = payload.get("scope", "")
        self.scopes: Set[str] = (
            set(raw_scope.split()) if isinstance(raw_scope, str) else set()
        )

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False

    def has_role(self, role: str) -> bool:
        """Check for a realm role or an unqualified client role."""
        return role in self.roles

    def has_client_role(self, client_id: str, role: str) -> bool:
        """Check whether the user has a role on one specific Keycloak client."""
        return role in self.client_roles.get(client_id, set())

    def has_scope(self, scope: str) -> bool:
        """Check whether the token includes an OIDC scope."""
        return scope in self.scopes

    def __str__(self) -> str:
        return f"KeycloakUser({self.username})"
