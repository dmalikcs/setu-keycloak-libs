from types import SimpleNamespace
from unittest.mock import patch

from setu_keycloak.claims import KeycloakUser
from setu_keycloak.permissions import (
    HasKeycloakRole,
    HasKeycloakScope,
    IsKeycloakAuthenticated,
    IsKeycloakApiUser,
    IsKeycloakStaffOrSuperuser,
)


def test_is_keycloak_authenticated_allows_keycloak_user():
    request = SimpleNamespace(user=KeycloakUser({"sub": "user-123"}))

    assert IsKeycloakAuthenticated().has_permission(request, None)


def test_is_keycloak_authenticated_denies_anonymous_user():
    request = SimpleNamespace(user=SimpleNamespace(is_authenticated=False))

    assert not IsKeycloakAuthenticated().has_permission(request, None)


def test_is_keycloak_authenticated_denies_non_keycloak_authenticated_user():
    request = SimpleNamespace(user=SimpleNamespace(is_authenticated=True))

    assert not IsKeycloakAuthenticated().has_permission(request, None)


def test_api_user_permission_allows_a_role_from_the_configured_client():
    configured_settings = SimpleNamespace(
        configured=True,
        KEYCLOAK_API_CLIENT_ID="setu-iot-ms",
        KEYCLOAK_API_USER_ROLE="IOT_API_USER",
    )
    request = SimpleNamespace(
        user=KeycloakUser(
            {
                "sub": "api-user",
                "resource_access": {
                    "setu-iot-ms": {"roles": ["IOT_API_USER"]},
                },
            }
        )
    )

    with patch("setu_keycloak.permissions.settings", configured_settings):
        assert IsKeycloakApiUser().has_permission(request, None)
        assert IsKeycloakStaffOrSuperuser().has_permission(request, None)


def test_api_user_permission_denies_roles_from_other_clients_and_realm():
    configured_settings = SimpleNamespace(
        configured=True,
        KEYCLOAK_API_CLIENT_ID="setu-iot-ms",
        KEYCLOAK_API_USER_ROLE="IOT_API_USER",
    )
    request = SimpleNamespace(
        user=KeycloakUser(
            {
                "sub": "unscoped-user",
                "realm_access": {"roles": ["IOT_API_USER"]},
                "resource_access": {
                    "setu-core-ms": {"roles": ["IOT_API_USER"]},
                },
            }
        )
    )

    with patch("setu_keycloak.permissions.settings", configured_settings):
        assert not IsKeycloakApiUser().has_permission(request, None)


def test_api_user_permission_checks_only_the_configured_role():
    configured_settings = SimpleNamespace(
        configured=True,
        KEYCLOAK_API_CLIENT_ID="setu-iot-ms",
        KEYCLOAK_API_USER_ROLE="IOT_API_USER",
    )
    request = SimpleNamespace(
        user=KeycloakUser(
            {
                "sub": "reader-user",
                "resource_access": {
                    "setu-iot-ms": {
                        "roles": ["IOT_API_USER", "IOT_API_ADMIN"]
                    },
                },
            }
        )
    )

    with patch("setu_keycloak.permissions.settings", configured_settings):
        assert IsKeycloakApiUser().has_permission(request, None)
        request.user = KeycloakUser(
            {
                "sub": "different-role",
                "resource_access": {
                    "setu-iot-ms": {"roles": ["IOT_API_ADMIN"]},
                },
            }
        )
        assert not IsKeycloakApiUser().has_permission(request, None)


def test_api_user_permission_defaults_to_api_user_role():
    configured_settings = SimpleNamespace(
        configured=True,
        KEYCLOAK_API_CLIENT_ID="setu-iot-ms",
    )
    request = SimpleNamespace(
        user=KeycloakUser(
            {
                "sub": "api-user",
                "resource_access": {
                    "setu-iot-ms": {"roles": ["API_USER"]},
                },
            }
        )
    )

    with patch("setu_keycloak.permissions.settings", configured_settings):
        assert IsKeycloakApiUser().has_permission(request, None)


def test_has_keycloak_role_checks_only_configured_api_client():
    configured_settings = SimpleNamespace(
        configured=True,
        KEYCLOAK_API_CLIENT_ID="setu-iot-ms",
    )
    request = SimpleNamespace(
        user=KeycloakUser(
            {
                "sub": "api-user",
                "resource_access": {
                    "setu-iot-ms": {"roles": ["device-reader"]},
                    "setu-core-ms": {"roles": ["core-admin"]},
                },
            }
        )
    )

    with patch("setu_keycloak.permissions.settings", configured_settings):
        assert HasKeycloakRole("device-reader").has_permission(request, None)
        assert not HasKeycloakRole("core-admin").has_permission(request, None)


def test_has_keycloak_role_reads_required_role_from_view():
    configured_settings = SimpleNamespace(
        configured=True,
        KEYCLOAK_API_CLIENT_ID="setu-iot-ms",
    )
    request = SimpleNamespace(
        user=KeycloakUser(
            {
                "sub": "device-reader",
                "resource_access": {
                    "setu-iot-ms": {"roles": ["iot_device_read"]},
                },
            }
        )
    )
    view = SimpleNamespace(required_keycloak_role="iot_device_read")

    with patch("setu_keycloak.permissions.settings", configured_settings):
        assert HasKeycloakRole().has_permission(request, view)
        assert not HasKeycloakRole().has_permission(
            request, SimpleNamespace()
        )


def test_has_keycloak_role_uses_the_role_for_the_request_method():
    configured_settings = SimpleNamespace(
        configured=True,
        KEYCLOAK_API_CLIENT_ID="setu-iot-ms",
    )
    request = SimpleNamespace(
        method="GET",
        user=KeycloakUser(
            {
                "sub": "staff-user",
                "resource_access": {
                    "setu-iot-ms": {
                        "roles": [
                            "core.staff.view",
                            "core.staff.create",
                            "core.staff.manage",
                        ],
                    },
                },
            }
        ),
    )
    view = SimpleNamespace(
        required_keycloak_role="legacy.role",
        required_keycloak_roles_by_method={
            "GET": "core.staff.view",
            "POST": "core.staff.create",
            "PUT": "core.staff.manage",
            "PATCH": "core.staff.manage",
            "DELETE": "core.staff.manage",
        },
    )

    with patch("setu_keycloak.permissions.settings", configured_settings):
        permission = HasKeycloakRole()
        for method in ("GET", "POST", "PUT", "PATCH", "DELETE"):
            request.method = method
            assert permission.has_permission(request, view)

        request.method = "OPTIONS"
        assert not permission.has_permission(request, view)


def test_has_keycloak_role_denies_unmapped_or_blank_method_roles():
    configured_settings = SimpleNamespace(
        configured=True,
        KEYCLOAK_API_CLIENT_ID="setu-iot-ms",
    )
    request = SimpleNamespace(
        method="POST",
        user=KeycloakUser(
            {
                "sub": "staff-user",
                "resource_access": {
                    "setu-iot-ms": {"roles": ["core.staff.create"]},
                },
            }
        ),
    )
    view = SimpleNamespace(
        required_keycloak_role="core.staff.create",
        required_keycloak_roles_by_method={"GET": "core.staff.view", "POST": " "},
    )

    with patch("setu_keycloak.permissions.settings", configured_settings):
        assert not HasKeycloakRole().has_permission(request, view)
        request.method = "OPTIONS"
        assert not HasKeycloakRole().has_permission(request, view)


def test_has_keycloak_role_uses_get_role_for_head_unless_head_is_mapped():
    configured_settings = SimpleNamespace(
        configured=True,
        KEYCLOAK_API_CLIENT_ID="setu-iot-ms",
    )
    request = SimpleNamespace(
        method="HEAD",
        user=KeycloakUser(
            {
                "sub": "staff-user",
                "resource_access": {
                    "setu-iot-ms": {
                        "roles": ["core.staff.view", "core.staff.head"],
                    },
                },
            }
        ),
    )
    view = SimpleNamespace(
        required_keycloak_roles_by_method={
            "GET": "core.staff.view",
            "HEAD": "core.staff.head",
        }
    )

    with patch("setu_keycloak.permissions.settings", configured_settings):
        assert HasKeycloakRole().has_permission(request, view)

        del view.required_keycloak_roles_by_method["HEAD"]
        request.user = KeycloakUser(
            {
                "sub": "staff-user",
                "resource_access": {
                    "setu-iot-ms": {"roles": ["core.staff.view"]},
                },
            }
        )
        assert HasKeycloakRole().has_permission(request, view)


def test_has_keycloak_role_constructor_roles_still_take_precedence():
    configured_settings = SimpleNamespace(
        configured=True,
        KEYCLOAK_API_CLIENT_ID="setu-iot-ms",
    )
    request = SimpleNamespace(
        method="POST",
        user=KeycloakUser(
            {
                "sub": "staff-user",
                "resource_access": {
                    "setu-iot-ms": {"roles": ["constructor.role"]},
                },
            }
        ),
    )
    view = SimpleNamespace(
        required_keycloak_roles_by_method={"POST": "view.role"}
    )

    with patch("setu_keycloak.permissions.settings", configured_settings):
        assert HasKeycloakRole("constructor.role").has_permission(request, view)
        assert not HasKeycloakRole().has_permission(request, view)


def test_has_keycloak_scope_requires_all_requested_scopes():
    request = SimpleNamespace(
        user=KeycloakUser({"sub": "api-user", "scope": "devices:read devices:write"})
    )

    assert HasKeycloakScope(["devices:read", "devices:write"]).has_permission(
        request, None
    )
    assert not HasKeycloakScope(["devices:read", "admin:all"]).has_permission(
        request, None
    )
