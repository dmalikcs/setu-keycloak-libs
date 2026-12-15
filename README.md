# setu-keycloak-lib

Shared Keycloak integration library for Setu microservices.

The import package is `setu_keycloak`. Add `setu_keycloak` to
`INSTALLED_APPS` and include its URLconf. Its Django app configuration adds the
Allauth apps, middleware, backend, and Keycloak provider settings
automatically. The app config updates Django settings during app loading to
support this two-entry integration; this depends on Django's app loading order.
Set the Keycloak values in the environment before starting the service.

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

Include the shared authentication routes in the service URL configuration:

```python
from django.urls import include, path

urlpatterns = [
    path("", include("setu_keycloak.django_allauth.urls")),
]
```

The package has no defaults for required Keycloak configuration. Before
starting Django, set all of the following environment variables:

- `KEYCLOAK_CLIENT_SECRET`
- `KEYCLOAK_CLIENT_ID`
- `KEYCLOAK_REALM`
- `KEYCLOAK_SERVER_URL` (public HTTP or HTTPS base URL)
- `KEYCLOAK_INTERNAL_URL` (HTTP or HTTPS base URL reachable by the Django service)
- `KEYCLOAK_AUDIENCE` (this API's expected audience)

Startup fails with `ImproperlyConfigured` if a required value is missing,
blank, or invalid. `KEYCLOAK_ALGORITHMS` and `KEYCLOAK_JWKS_CACHE_TTL` are
optional. `KEYCLOAK_ISSUER` optionally overrides the expected token issuer; by
default it is derived from `KEYCLOAK_SERVER_URL` and `KEYCLOAK_REALM`.
The consuming service can set `KEYCLOAK_API_ISSUER` in Django settings to
override the issuer used for API bearer-token validation without changing the
issuer used by the Django Admin OIDC provider. If unset, it uses
`KEYCLOAK_ISSUER`.
`KEYCLOAK_API_CLIENT_ID` identifies this service's API client. Set it in the
consuming service's Django settings; if unset, the library falls back to the
environment value and then `KEYCLOAK_CLIENT_ID`.

The app also configures Django REST Framework to use
`setu_keycloak.authentication.KeycloakAuthentication` as its default
authentication class. Existing DRF authentication classes are retained after
the Keycloak backend. The backend validates bearer-token signatures, issuer,
and audience, fetches signing keys from Keycloak JWKS, and returns a stateless
`KeycloakUser`.
The JWKS signing-key request uses `KEYCLOAK_INTERNAL_URL`, so configure it to
an address reachable from the service runtime (for example, the Keycloak
container's service name when both containers share a Docker network).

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

The app adds `IsKeycloakApiUser` as a baseline permission. Any authenticated
user with the configured API role can access protected endpoints; the API does
not distinguish SPA admins from staff. Assign this service-specific client
role to users or groups. A role assigned only to the SPA client does not
authorize the API.

```python
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": [
        "setu_keycloak.permissions.IsKeycloakApiUser",
    ],
}
```

Public views can explicitly use DRF's `AllowAny`. Use `HasKeycloakRole` with a
view attribute for a declarative, per-view client role:

```python
from rest_framework.views import APIView
from setu_keycloak.permissions import HasKeycloakRole, IsKeycloakApiUser


class DeviceListView(APIView):
    permission_classes = [IsKeycloakApiUser, HasKeycloakRole]
    required_keycloak_role = "iot_device_read"
```

`HasKeycloakRole` also accepts `HasKeycloakRole("iot_device_read")` or a list of
roles in its constructor. If neither a constructor role nor
`required_keycloak_role` is provided, it denies access. `HasKeycloakScope`
remains available for checking ordinary OIDC scopes.
