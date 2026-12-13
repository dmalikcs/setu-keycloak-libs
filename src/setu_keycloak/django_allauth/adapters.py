"""django-allauth adapters for Keycloak-backed admin access."""

from allauth.account.adapter import DefaultAccountAdapter
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.conf import settings
from django.shortcuts import render


def _roles(sociallogin) -> set[str]:
    extra = sociallogin.account.extra_data or {}
    if not isinstance(extra, dict):
        return set()

    claim_sources = [extra]
    for key in ("userinfo", "id_token"):
        claims = extra.get(key)
        if isinstance(claims, dict):
            claim_sources.append(claims)

    roles = set()
    for claims in claim_sources:
        realm_access = claims.get("realm_access")
        if not isinstance(realm_access, dict):
            continue
        claim_roles = realm_access.get("roles", [])
        if isinstance(claim_roles, list):
            roles.update(role for role in claim_roles if isinstance(role, str))
    return roles


def _configured_roles(setting_name: str, defaults: set[str]) -> set[str]:
    configured = getattr(settings, setting_name, defaults)
    if isinstance(configured, str):
        return {role.strip() for role in configured.split(",") if role.strip()}
    return set(configured)


class NoLocalSignupAccountAdapter(DefaultAccountAdapter):
    """Disable local username/password signup."""

    def is_open_for_signup(self, request) -> bool:
        return False


class KeycloakSocialAdapter(DefaultSocialAccountAdapter):
    """Allow only configured Keycloak roles to access the Django admin."""

    def is_open_for_signup(self, request, sociallogin) -> bool:
        roles = _roles(sociallogin)
        permitted_roles = _configured_roles(
            "KEYCLOAK_STAFF_ROLES", {"staff"}
        ) | _configured_roles(
            "KEYCLOAK_SUPERUSER_ROLES", {"admin", "superuser"}
        )
        return bool(roles & permitted_roles)

    def pre_social_login(self, request, sociallogin) -> None:
        roles = _roles(sociallogin)
        staff_roles = _configured_roles("KEYCLOAK_STAFF_ROLES", {"staff"})
        superuser_roles = _configured_roles(
            "KEYCLOAK_SUPERUSER_ROLES", {"admin", "superuser"}
        )
        if not roles & (staff_roles | superuser_roles):
            template = getattr(
                settings, "KEYCLOAK_ACCESS_DENIED_TEMPLATE", "access_denied.html"
            )
            raise ImmediateHttpResponse(render(request, template, status=403))

        user = sociallogin.user
        user.is_staff = True
        user.is_superuser = bool(roles & superuser_roles)
        if user.pk:
            user.save(update_fields=["is_staff", "is_superuser"])

    def populate_user(self, request, sociallogin, data):
        user = super().populate_user(request, sociallogin, data)
        roles = _roles(sociallogin)
        superuser_roles = _configured_roles(
            "KEYCLOAK_SUPERUSER_ROLES", {"admin", "superuser"}
        )
        user.is_staff = True
        user.is_superuser = bool(roles & superuser_roles)
        return user
