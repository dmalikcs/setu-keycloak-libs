# setu-keycloak-lib

Shared Keycloak integration library for Setu microservices.

The import package is `setu_keycloak`. Add `setu_keycloak` to
`INSTALLED_APPS` and include its URLconf. Its Django app configuration enables
the Admin and API integrations independently, controlled by these Django
settings:

```python
KEYCLOAK_ENABLED = True
KEYCLOAK_DJANGO_ADMIN_ENABLED = True
KEYCLOAK_API_INTEGRATION_ENABLED = True
```

The switches default to `True` when omitted, preserving the existing setup.
The master switch disables both integrations; each integration switch can
disable its feature independently. Active integration settings are applied
during Django app loading.

Install the package from GitHub with:

```bash
pip install "setu-keycloak-lib @ git+https://github.com/dmalikcs/setu-keycloak-libs.git"
```

## Package layout

- `setu_keycloak.conf`: shared configuration loading, validation, and provider settings
- `setu_keycloak.claims`: Keycloak claim and user representation
- `setu_keycloak.authentication`: Django REST Framework bearer-token authentication
- `setu_keycloak.permissions`: API, role, and scope permission classes
- `setu_keycloak.django_allauth.settings`: reusable Allauth, login, and cookie settings builders
- `setu_keycloak.django_allauth.adapters`: local-signup and Keycloak role adapters
- `setu_keycloak.django_allauth.views`: admin login redirect and Keycloak logout view
- `setu_keycloak.django_allauth.urls`: login, logout, and Allauth URL patterns

Add the library to Django settings:

```python
INSTALLED_APPS += ["setu_keycloak"]
```

Include the shared authentication routes in the service URL configuration.
The URLconf exposes routes only when both `KEYCLOAK_ENABLED` and
`KEYCLOAK_DJANGO_ADMIN_ENABLED` are true:

```python
from django.urls import include, path

urlpatterns = [
    path("", include("setu_keycloak.django_allauth.urls")),
]
```

Only provide configuration required by enabled integrations. With both
integrations disabled, no Keycloak environment variables are required.

The Admin integration requires:

- `KEYCLOAK_CLIENT_SECRET`
- `KEYCLOAK_CLIENT_ID`
- `KEYCLOAK_REALM`
- `KEYCLOAK_SERVER_URL` (public HTTP or HTTPS base URL)
- `KEYCLOAK_INTERNAL_URL` (HTTP or HTTPS base URL reachable by the Django service)

The API integration requires `KEYCLOAK_REALM`, `KEYCLOAK_INTERNAL_URL`, and
`KEYCLOAK_AUDIENCE`. Configure `KEYCLOAK_API_CLIENT_ID` in Django settings or
the environment. Set `KEYCLOAK_API_ISSUER` in Django settings or the
environment; otherwise the library uses `KEYCLOAK_ISSUER` or derives it from
`KEYCLOAK_SERVER_URL` and `KEYCLOAK_REALM`. `KEYCLOAK_CLIENT_SECRET` is needed
for API validation only when using an HMAC algorithm.

Startup fails with `ImproperlyConfigured` if a required value for an enabled
integration is missing, blank, or invalid. `KEYCLOAK_ALGORITHMS` and
`KEYCLOAK_JWKS_CACHE_TTL` are optional for the API integration. The Admin
issuer can be overridden with `KEYCLOAK_ISSUER`.

When enabled, the API integration configures DRF authentication and its
`IsKeycloakApiUser`/`HasKeycloakRole` default permissions. When disabled, the
library leaves DRF's configured defaults unchanged. Explicit Keycloak
permissions on individual views remain in effect and fail closed. Configure
alternative DRF authentication and permissions before disabling API
integration on exposed endpoints; otherwise DRF's own defaults may allow
unauthenticated requests.

The app also configures Django REST Framework to use
`setu_keycloak.authentication.KeycloakAuthentication` as its default
authentication class. Existing DRF authentication classes are retained after
the Keycloak backend. The backend validates bearer-token signatures, issuer,
and audience, fetches signing keys from Keycloak JWKS, and returns a stateless
`KeycloakUser`.
The JWKS signing-key request uses `KEYCLOAK_INTERNAL_URL`, so configure it to
an address reachable from the service runtime (for example, the Keycloak
container's service name when both containers share a Docker network).

## Resolving a service-local user

`KeycloakAuthentication` leaves `request.user` as the validated
`KeycloakUser`. Services that link Keycloak identities to local accounts can
optionally configure `KEYCLOAK_LOCAL_USER_RESOLVER` as a dotted import path or
a callable accepting that principal, then use the request-scoped helper:

```python
from setu_keycloak.local_user import get_local_user

local_user = get_local_user(request)
```

The resolver should use the principal's `id` (the token's `sub`) and return the
linked account or `None`. The helper caches that result on the request, including
`None`; with no resolver configured it returns `None`. It does not create or
link accounts, or fall back to email or username. Services remain responsible
for checking local-account activity, profile, and permissions. The Keycloak
principal remains `request.user` for Keycloak role and permission checks.

## Separate Admin and API roles

The Django Admin adapter checks roles on the OIDC client identified by
`KEYCLOAK_CLIENT_ID`. Its default staff and superuser roles are
`django-admin-staff` and `django-admin-superuser`. Configure these lists with
`KEYCLOAK_DJANGO_ADMIN_STAFF_ROLES` and
`KEYCLOAK_DJANGO_ADMIN_SUPERUSER_ROLES`. Assign these client roles to
service-specific Keycloak groups; group membership alone is not checked. The
roles must be present in the OIDC claims exposed to Allauth.
The package provides its default access-denied page at
`setu_keycloak/access_denied.html`; set `KEYCLOAK_ACCESS_DENIED_TEMPLATE` in
Django settings to use a service-specific template instead.

API role policy is read from the consuming service's Django settings, scoped to
`KEYCLOAK_API_CLIENT_ID`. The library requires one client role; it defaults to
`API_USER`, and each service can set its role name:

```python
KEYCLOAK_API_CLIENT_ID = "setu-iot-ms"
KEYCLOAK_API_USER_ROLE = "IOT_API_USER"
```

The app adds `IsKeycloakApiUser` and `HasKeycloakRole` as default permissions.
Requests must have the configured API-user role and the view's required role.
Set either `required_keycloak_role` for one role across all methods or
`required_keycloak_roles_by_method` for method-specific roles. If the required
role is missing or blank, access is denied. Assign these service-specific client
roles to users or groups. A role assigned only to the SPA client does not
authorize the API.

```python
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": [
        "setu_keycloak.permissions.IsKeycloakApiUser",
        "setu_keycloak.permissions.HasKeycloakRole",
    ],
}
```

The app adds these permissions automatically, so normally only declare the
role on each view. Public views can explicitly use DRF's `AllowAny`.

```python
from rest_framework.views import APIView


class DeviceListView(APIView):
    required_keycloak_role = "iot_device_read"


class StaffCreateAPIView(APIView):
    required_keycloak_roles_by_method = {
        "GET": "core.staff.view",
        "POST": "core.staff.create",
    }


class StaffUpdateAPIView(APIView):
    required_keycloak_roles_by_method = {
        "GET": "core.staff.manage",
        "PUT": "core.staff.manage",
        "PATCH": "core.staff.manage",
        "DELETE": "core.staff.manage",
    }
```

`HEAD` uses the `GET` role unless a `HEAD` role is explicitly mapped.
Unmapped methods, including `OPTIONS`, are denied.

Setting `permission_classes` on a view replaces the defaults; include both
`IsKeycloakApiUser` and `HasKeycloakRole` there when the view still requires
both checks. `HasKeycloakRole` also accepts `HasKeycloakRole("iot_device_read")`
or a list of roles in its constructor. If no constructor role is provided and
neither view attribute supplies a role, access is denied. Constructor roles
take precedence over view attributes.
`HasKeycloakScope` remains available for checking ordinary OIDC scopes.
