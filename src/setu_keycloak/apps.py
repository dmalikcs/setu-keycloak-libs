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
        keycloak_settings = build_keycloak_settings(
            api_client_id=getattr(settings, "KEYCLOAK_API_CLIENT_ID", None),
            api_issuer=getattr(settings, "KEYCLOAK_API_ISSUER", None),
        )
        allauth_settings = build_allauth_settings(
            installed_apps=settings.INSTALLED_APPS,
            middleware=settings.MIDDLEWARE,
        )
        # Django is iterating this list during app population; mutate it in place
        # so the required Allauth apps are discovered in the same pass.
        settings.INSTALLED_APPS[:] = allauth_settings.pop("INSTALLED_APPS")
        for name, value in allauth_settings.items():
            if name == "MIDDLEWARE":
                settings.MIDDLEWARE = value
            else:
                setattr(settings, name, value)

        existing_providers = getattr(settings, "SOCIALACCOUNT_PROVIDERS", {})
        keycloak_settings["SOCIALACCOUNT_PROVIDERS"] = {
            **existing_providers,
            **keycloak_settings["SOCIALACCOUNT_PROVIDERS"],
        }
        for name, value in keycloak_settings.items():
            setattr(settings, name, value)

        for name, value in build_keycloak_url_settings().items():
            setattr(settings, name, value)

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
        settings.REST_FRAMEWORK = rest_framework_settings
        from rest_framework.settings import api_settings

        existing_permission_classes = rest_framework_settings.get(
            "DEFAULT_PERMISSION_CLASSES", []
        )
        if isinstance(existing_permission_classes, str):
            existing_permission_classes = [existing_permission_classes]
        keycloak_permission_class = "setu_keycloak.permissions.IsKeycloakApiUser"
        rest_framework_settings["DEFAULT_PERMISSION_CLASSES"] = [
            keycloak_permission_class,
            *(
                permission_class
                for permission_class in existing_permission_classes
                if permission_class != keycloak_permission_class
            ),
        ]
        settings.REST_FRAMEWORK = rest_framework_settings
        api_settings.reload()
