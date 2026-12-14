"""Django REST Framework bearer-token authentication for Keycloak."""

import logging
from typing import Any, Dict, Optional, Tuple

import jwt
from jwt import PyJWKClient
from django.conf import settings
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from setu_keycloak.claims import KeycloakUser

logger = logging.getLogger(__name__)


class KeycloakAuthentication(BaseAuthentication):
    """Authenticate bearer tokens against Keycloak's signing keys."""

    _jwks_client: Optional[PyJWKClient] = None
    _jwks_client_url: Optional[str] = None

    @classmethod
    def get_jwks_client(cls) -> PyJWKClient:
        certs_url = (
            f"{settings.KEYCLOAK_INTERNAL_URL}/realms/{settings.KEYCLOAK_REALM}"
            "/protocol/openid-connect/certs"
        )
        if cls._jwks_client is None or cls._jwks_client_url != certs_url:
            cls._jwks_client = PyJWKClient(
                certs_url,
                cache_keys=True,
                max_cached_keys=16,
                cache_jwk_set=True,
                lifespan=getattr(settings, "KEYCLOAK_JWKS_CACHE_TTL", 3600),
            )
            cls._jwks_client_url = certs_url
        return cls._jwks_client

    def authenticate(self, request) -> Optional[Tuple[KeycloakUser, str]]:
        auth_header = get_authorization_header(request).split()
        if not auth_header or auth_header[0].lower() != b"bearer":
            return None

        if len(auth_header) == 1:
            raise AuthenticationFailed("Invalid bearer header: token missing.")
        if len(auth_header) > 2:
            raise AuthenticationFailed("Invalid bearer header: token contains spaces.")

        token = auth_header[1].decode("utf-8")
        payload = self.validate_token(token)
        return KeycloakUser(payload), token

    def validate_token(self, token: str) -> Dict[str, Any]:
        """Validate a token signature and its configured claims."""
        try:
            unverified_header = jwt.get_unverified_header(token)
            algorithm = unverified_header.get("alg")

            allowed_algorithms = getattr(settings, "KEYCLOAK_ALGORITHMS", ["RS256"])
            if algorithm not in allowed_algorithms:
                raise AuthenticationFailed(
                    f"Algorithm '{algorithm}' is not permitted."
                )

            audience = settings.KEYCLOAK_AUDIENCE
            issuer = settings.KEYCLOAK_API_ISSUER
            if algorithm in {"HS256", "HS384", "HS512"}:
                return jwt.decode(
                    token,
                    settings.KEYCLOAK_CLIENT_SECRET,
                    algorithms=[algorithm],
                    options={"verify_aud": True, "verify_iss": True},
                    audience=audience,
                    issuer=issuer,
                )

            signing_key = self.get_jwks_client().get_signing_key_from_jwt(token)
            return jwt.decode(
                token,
                signing_key.key,
                algorithms=allowed_algorithms,
                options={
                    "verify_aud": True,
                    "verify_iss": True,
                },
                audience=audience,
                issuer=issuer,
            )

        except AuthenticationFailed:
            raise
        except jwt.ExpiredSignatureError as exc:
            logger.warning("Keycloak token validation failed: token expired: %s", exc)
            raise AuthenticationFailed("Token has expired.") from exc
        except jwt.PyJWTError as exc:
            logger.warning("Keycloak token validation failed: %s", exc)
            raise AuthenticationFailed(
                f"Token validation failed: {exc}"
            ) from exc
