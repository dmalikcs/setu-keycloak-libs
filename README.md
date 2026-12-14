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
`KEYCLOAK_API_CLIENT_ID` identifies this service's API client and defaults to
`KEYCLOAK_CLIENT_ID`.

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

The API permission checks roles only on `KEYCLOAK_API_CLIENT_ID` (defaults to
`KEYCLOAK_CLIENT_ID`). By default, `api-user` or `api-admin` grants API access;
configure the allowed list with `KEYCLOAK_API_ALLOWED_ROLES`. A Keycloak
`platform-admin` composite role can contain each service's `api-admin` client
role. Each service then authorizes against its own client's role.

`IsKeycloakApiUser` is the package's default API permission. Public views can
explicitly use DRF's `AllowAny`. For more granular access, use the
service-scoped `request.user.has_client_role(client_id, role)` check in a
permission, or apply `HasKeycloakRole` / `HasKeycloakScope`:

```python
from rest_framework.views import APIView
from setu_keycloak.permissions import HasKeycloakRole


class ProtectedView(APIView):
    permission_classes = [HasKeycloakRole("api-admin")]
```
