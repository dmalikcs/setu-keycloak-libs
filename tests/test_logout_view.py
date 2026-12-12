from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

from setu_keycloak.django_allauth import views


def test_admin_login_redirect_preserves_next_url(monkeypatch):
    reverse_calls = []

    def fake_reverse(view_name, kwargs=None):
        reverse_calls.append((view_name, kwargs))
        if view_name == "openid_connect_login":
            return "/accounts/openid_connect/keycloak/login/"
        return "/admin/"

    monkeypatch.setattr(views, "reverse", fake_reverse)
    monkeypatch.setattr(views, "redirect", lambda url: url)
    request = SimpleNamespace(GET={"next": "/dashboard/?filter=a&sort=b"})

    response = views.admin_login_redirect(request)

    assert response == (
        "/accounts/openid_connect/keycloak/login/"
        "?process=login&next=/dashboard/%3Ffilter%3Da%26sort%3Db"
    )
    assert reverse_calls == [
        ("openid_connect_login", {"provider_id": "keycloak"}),
    ]


def test_keycloak_logout_clears_session_and_redirects(monkeypatch):
    logout_requests = []
    monkeypatch.setattr(
        views,
        "settings",
        SimpleNamespace(
            KEYCLOAK_CLIENT_ID="iot-service",
            KEYCLOAK_URL="https://login.example.test",
            KEYCLOAK_REALM="swachh",
        ),
    )
    monkeypatch.setattr(views, "logout", logout_requests.append)
    monkeypatch.setattr(views, "reverse", lambda name: "/admin/")
    monkeypatch.setattr(views, "redirect", lambda url: url)
    request = SimpleNamespace(
        build_absolute_uri=lambda path: f"https://service.example.test{path}"
    )

    response = views.keycloak_logout(request)

    parsed_url = urlsplit(response)
    assert logout_requests == [request]
    assert parsed_url.scheme == "https"
    assert parsed_url.netloc == "login.example.test"
    assert parsed_url.path == (
        "/realms/swachh/protocol/openid-connect/logout"
    )
    assert parse_qs(parsed_url.query) == {
        "client_id": ["iot-service"],
        "post_logout_redirect_uri": ["https://service.example.test/admin/"],
    }
