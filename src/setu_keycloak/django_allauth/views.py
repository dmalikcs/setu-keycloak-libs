"""Django views for Keycloak-backed Allauth flows."""

from urllib.parse import quote, urlencode

from django.conf import settings
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.urls import reverse


def admin_login_redirect(request):
    login = reverse("openid_connect_login", kwargs={"provider_id": "keycloak"})
    next_url = request.GET.get("next") or reverse("admin:index")
    return redirect(f"{login}?process=login&next={quote(next_url)}")


def keycloak_logout(request):
    logout(request)
    params = urlencode(
        {
            "client_id": settings.KEYCLOAK_CLIENT_ID,
            "post_logout_redirect_uri": request.build_absolute_uri(
                reverse("admin:index")
            ),
        }
    )
    logout_url = (
        f"{settings.KEYCLOAK_URL}/realms/{settings.KEYCLOAK_REALM}"
        f"/protocol/openid-connect/logout?{params}"
    )
    return redirect(logout_url)
