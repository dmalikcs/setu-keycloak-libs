"""Optional service-specific local-user resolution for Keycloak requests."""

from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string

from setu_keycloak.claims import KeycloakUser


_CACHE_ATTRIBUTE = "_setu_keycloak_local_user_cache"
_UNRESOLVED = object()


def get_local_user(request: Any) -> Any | None:
    """Resolve and cache the local account linked to a request's Keycloak user.

    Configure ``KEYCLOAK_LOCAL_USER_RESOLVER`` as a dotted import path or
    callable accepting a ``KeycloakUser`` and returning a local account or
    ``None``. No resolver is required; without one, this returns ``None``.
    """
    principal = getattr(request, "user", None)
    cached = getattr(request, _CACHE_ATTRIBUTE, _UNRESOLVED)
    if cached is not _UNRESOLVED and cached[0] is principal:
        return cached[1]

    local_user = None
    if isinstance(principal, KeycloakUser) and isinstance(principal.id, str):
        if principal.id:
            resolver_setting = getattr(
                settings, "KEYCLOAK_LOCAL_USER_RESOLVER", None
            )
            if isinstance(resolver_setting, str):
                resolver = import_string(resolver_setting)
            else:
                resolver = resolver_setting

            if resolver is not None:
                if not callable(resolver):
                    raise ImproperlyConfigured(
                        "KEYCLOAK_LOCAL_USER_RESOLVER must be a dotted import "
                        "path or callable."
                    )
                local_user = resolver(principal)

    setattr(request, _CACHE_ATTRIBUTE, (principal, local_user))
    return local_user
