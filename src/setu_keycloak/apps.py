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
        keycloak_settings = build_keycloak_settings()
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
