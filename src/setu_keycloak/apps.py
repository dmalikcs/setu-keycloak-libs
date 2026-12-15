"""Django application configuration for setu-keycloak-lib."""

from django.apps import AppConfig
from django.conf import settings

from setu_keycloak.conf import build_keycloak_settings
from setu_keycloak.django_allauth.settings import (
    build_allauth_settings,
    build_keycloak_url_settings,
)


class SetuKeycloakConfig(AppConfig):
    name = "setu_keycloak"

    def __init__(self, app_name, app_module):
        super().__init__(app_name, app_module)
        self._configure_settings()

    @staticmethod
    def _configure_settings():
        keycloak_enabled = getattr(settings, "KEYCLOAK_ENABLED", True)
        admin_enabled = keycloak_enabled and getattr(
            settings, "KEYCLOAK_DJANGO_ADMIN_ENABLED", True
        )
        api_enabled = keycloak_enabled and getattr(
            settings, "KEYCLOAK_API_INTEGRATION_ENABLED", True
        )
        if (
            not admin_enabled
            and "django.contrib.admin" in settings.INSTALLED_APPS
            and getattr(settings, "LOGIN_URL", "/accounts/login/")
            == "/accounts/login/"
        ):
            settings.LOGIN_URL = "admin:login"
        if not admin_enabled and not api_enabled:
            return

        keycloak_settings = build_keycloak_settings(
            api_client_id=getattr(settings, "KEYCLOAK_API_CLIENT_ID", None),
            api_issuer=getattr(settings, "KEYCLOAK_API_ISSUER", None),
            admin_enabled=admin_enabled,
            api_enabled=api_enabled,
        )

        if admin_enabled:
            allauth_settings = build_allauth_settings(
                installed_apps=settings.INSTALLED_APPS,
                middleware=settings.MIDDLEWARE,
            )
            # Django is iterating this list during app population; mutate it in
            # place so the required Allauth apps are discovered in the same pass.
            settings.INSTALLED_APPS[:] = allauth_settings.pop("INSTALLED_APPS")
            for name, value in allauth_settings.items():
                if name == "MIDDLEWARE":
                    settings.MIDDLEWARE = value
                else:
                    setattr(settings, name, value)

            existing_providers = getattr(settings, "SOCIALACCOUNT_PROVIDERS", {})
            settings.SOCIALACCOUNT_PROVIDERS = {
                **existing_providers,
                **keycloak_settings["SOCIALACCOUNT_PROVIDERS"],
            }

            for name, value in build_keycloak_url_settings().items():
                setattr(settings, name, value)

        for name, value in keycloak_settings.items():
            if name != "SOCIALACCOUNT_PROVIDERS":
                setattr(settings, name, value)

        if api_enabled:
            rest_framework_settings = dict(getattr(settings, "REST_FRAMEWORK", {}))
            existing_authentication_classes = rest_framework_settings.get(
                "DEFAULT_AUTHENTICATION_CLASSES", []
            )
            if isinstance(existing_authentication_classes, str):
                existing_authentication_classes = [existing_authentication_classes]
            keycloak_authentication_class = (
                "setu_keycloak.authentication.KeycloakAuthentication"
            )
            rest_framework_settings["DEFAULT_AUTHENTICATION_CLASSES"] = [
                keycloak_authentication_class,
                *(
                    authentication_class
                    for authentication_class in existing_authentication_classes
                    if authentication_class != keycloak_authentication_class
                ),
            ]

            existing_permission_classes = rest_framework_settings.get(
                "DEFAULT_PERMISSION_CLASSES", []
            )
            if isinstance(existing_permission_classes, str):
                existing_permission_classes = [existing_permission_classes]
            keycloak_permission_classes = [
                "setu_keycloak.permissions.IsKeycloakApiUser",
                "setu_keycloak.permissions.HasKeycloakRole",
            ]
            rest_framework_settings["DEFAULT_PERMISSION_CLASSES"] = [
                *keycloak_permission_classes,
                *(
                    permission_class
                    for permission_class in existing_permission_classes
                    if permission_class not in keycloak_permission_classes
                ),
            ]
            settings.REST_FRAMEWORK = rest_framework_settings
            from rest_framework.settings import api_settings

            api_settings.reload()
