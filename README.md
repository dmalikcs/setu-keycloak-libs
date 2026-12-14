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
- `setu_keycloak.permissions`: Keycloak-authenticated permission class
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

Startup fails with `ImproperlyConfigured` if a required value is missing,
blank, or invalid. `KEYCLOAK_ALGORITHMS`, `KEYCLOAK_AUDIENCE`, and
`KEYCLOAK_JWKS_CACHE_TTL` are optional and have no defaults in this package.
The default `staff` realm role grants Django admin staff access, and the
`admin` and `superuser` realm roles grant superuser access. Override these
optional mappings with comma-separated `KEYCLOAK_STAFF_ROLES` and
`KEYCLOAK_SUPERUSER_ROLES` environment variables. Users without either role
are denied social signup/login to this admin integration, and local signup is
disabled.

The app also configures Django REST Framework to use
`setu_keycloak.authentication.KeycloakAuthentication` as its default
authentication class. Existing DRF authentication classes are retained after
the Keycloak backend. The backend validates bearer-token signatures against
Keycloak JWKS and returns a stateless `KeycloakUser`.
The JWKS signing-key request uses `KEYCLOAK_INTERNAL_URL`, so configure it to
an address reachable from the service runtime (for example, the Keycloak
container's service name when both containers share a Docker network).

Protect an API view with `IsKeycloakAuthenticated` to require a successfully
validated Keycloak bearer token:

```python
from rest_framework.views import APIView
from setu_keycloak.permissions import IsKeycloakAuthenticated


class ProtectedView(APIView):
    permission_classes = [IsKeycloakAuthenticated]
```
