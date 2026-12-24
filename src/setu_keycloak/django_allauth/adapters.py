"""django-allauth adapters for Keycloak-backed admin access."""

from allauth.account.adapter import DefaultAccountAdapter
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.conf import settings
from django.conf.locale import da
from django.shortcuts import render
from django.core.exceptions import ValidationError

def _client_roles(sociallogin, client_id: str) -> set[str]:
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
        resource_access = claims.get("resource_access")
        if not isinstance(resource_access, dict):
            continue
        client_access = resource_access.get(client_id)
        if not isinstance(client_access, dict):
            continue
        claim_roles = client_access.get("roles", [])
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
    """Allow only this service client's configured admin roles."""

    def is_open_for_signup(self, request, sociallogin) -> bool:
        roles = _client_roles(sociallogin, settings.KEYCLOAK_CLIENT_ID)
        permitted_roles = _configured_roles(
            "KEYCLOAK_DJANGO_ADMIN_STAFF_ROLES", {"django-admin-staff"}
        ) | _configured_roles(
            "KEYCLOAK_DJANGO_ADMIN_SUPERUSER_ROLES",
            {"django-admin-superuser"},
        )
        return bool(roles & permitted_roles)

    def pre_social_login(self, request, sociallogin) -> None:
        roles = _client_roles(sociallogin, settings.KEYCLOAK_CLIENT_ID)
        staff_roles = _configured_roles(
            "KEYCLOAK_DJANGO_ADMIN_STAFF_ROLES", {"django-admin-staff"}
        )
        superuser_roles = _configured_roles(
            "KEYCLOAK_DJANGO_ADMIN_SUPERUSER_ROLES",
            {"django-admin-superuser"},
        )
        if not roles & (staff_roles | superuser_roles):
            template = getattr(
                settings,
                "KEYCLOAK_ACCESS_DENIED_TEMPLATE",
                "setu_keycloak/access_denied.html",
            )
            raise ImmediateHttpResponse(render(request, template, status=403))

        user = sociallogin.user
        user.is_staff = True
        user.is_superuser = bool(roles & superuser_roles)
        if user.pk:
            user.save(update_fields=["is_staff", "is_superuser"])

    def populate_user(self, request, sociallogin, data):
        user = super().populate_user(request, sociallogin, data)
        roles = _client_roles(sociallogin, settings.KEYCLOAK_CLIENT_ID)
        superuser_roles = _configured_roles(
            "KEYCLOAK_DJANGO_ADMIN_SUPERUSER_ROLES",
            {"django-admin-superuser"},
        )
        user.is_staff = True
        user.is_superuser = bool(roles & superuser_roles)
        extra_data = sociallogin.account.extra_data
        id_token = extra_data.get("id_token")
        mobile_number = id_token.get("mobile_number")

        if not mobile_number:
            raise ValidationError(
                "Keycloak did not provide mobile_number."
            )

        user.mobile_number = mobile_number        
        return user
