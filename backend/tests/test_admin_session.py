from secrets import token_urlsafe

from app.core import security
from app.core.config import settings
from app.services.admin_access import provision

SESSION = "/api/auth/admin-session"
SUMMARY = "/api/admin/summary"


def test_admin_cookie_lifetime(db, client, monkeypatch):
    password = token_urlsafe(24)
    email = "session@example.com"
    provision(db, email, password)
    start = security.time()
    monkeypatch.setattr(security, "time", lambda: start)
    monkeypatch.setattr(settings, "app_env", "test")
    headers = {"X-Admin-Session": "1", "Origin": settings.cors_origin_list[0]}

    def login():
        reply = client.post(
            "/api/auth/login?audience=admin",
            headers=headers,
            json={"email": email, "password": password},
        )
        assert reply.json() == {"remaining": 600}
        cookie = reply.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=strict" in cookie
        return client.cookies.get("okhreni_admin")

    login()
    # Two tabs polling, including a retry at the same instant. Neither
    # successful reads nor denied requests can replace the login cookie.
    for elapsed in (1, 300, 599, 599):
        monkeypatch.setattr(security, "time", lambda elapsed=elapsed: start + elapsed)
        for path in (SESSION, SUMMARY, "/api/admin/inventory", "/api/admin/orders"):
            reply = client.get(path, headers=headers)
            assert reply.status_code == 200
            assert "set-cookie" not in reply.headers
            if path == SESSION:
                assert reply.json()["remaining"] == 600 - elapsed
    for elapsed in (600, 601, 1200):
        monkeypatch.setattr(security, "time", lambda elapsed=elapsed: start + elapsed)
        for method, path in (
            ("GET", SESSION),
            ("POST", SESSION),
            ("GET", SUMMARY),
            ("GET", "/api/admin/inventory"),
        ):
            reply = client.request(method, path, headers=headers)
            assert reply.status_code == 401
            assert "set-cookie" not in reply.headers

    start += 1200
    monkeypatch.setattr(security, "time", lambda: start)
    login()
    assert client.get(SUMMARY).status_code == 401
    assert (
        client.post(
            SESSION, headers={**headers, "Origin": "https://untrusted.example"}
        ).status_code
        == 403
    )
    monkeypatch.setattr(security, "time", lambda: start + 599)
    assert client.get(SESSION, headers=headers).json() == {"remaining": 1}
    assert client.post(SESSION, headers=headers).json() == {"remaining": 600}
    monkeypatch.setattr(security, "time", lambda: start + 1198)
    assert client.get(SUMMARY, headers=headers).status_code == 200
    monkeypatch.setattr(security, "time", lambda: start + 1199)
    assert client.get(SUMMARY, headers=headers).status_code == 401
    assert client.post(SESSION, headers=headers).status_code == 401
    original = login()
    assert client.post(SESSION, headers=headers).status_code == 200
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert client.get(SESSION, headers=headers).status_code == 401
    assert (
        client.get(
            SUMMARY, headers={**headers, "Cookie": "okhreni_admin=" + original}
        ).status_code
        == 401
    )
    monkeypatch.setattr(settings, "app_env", "production")
    login()
    assert all(c.secure for c in client.cookies.jar)


def test_customer_admin_cookie_isolation(client, db, monkeypatch):
    monkeypatch.setattr(settings, "app_env", "test")
    admin = {"email": "staff@example.com", "password": token_urlsafe(20)}
    provision(db, admin["email"], admin["password"])
    a = {"X-Admin-Session": "1"}
    c = {"X-Customer-Session": "1"}
    profile = "/api/customer/profile"
    session = "/api/auth/customer-session"
    buyer = {"email": "buyer@example.com", "password": token_urlsafe(20)}
    result = client.post(
        "/api/auth/register", headers=c, json={**buyer, "full_name": "Test Buyer"}
    )
    assert result.status_code == 201 and set(result.json()) == {"remaining"}
    assert "httponly" in result.headers["set-cookie"].lower()

    def admin_login():
        assert (
            client.post(
                "/api/auth/login?audience=admin", json=admin, headers=a
            ).status_code
            == 200
        )

    admin_login()
    assert client.get(SUMMARY, headers=c).status_code == 403
    assert client.get(profile, headers=a).status_code == 403
    assert client.get(profile, headers={**a, **c}).status_code == 401
    assert (
        client.get(profile, headers={**c, "Origin": "https://evil.example"}).status_code
        == 403
    )
    assert client.post("/api/auth/logout", headers=a).status_code == 204
    assert client.get(profile, headers=c).status_code == 200
    admin_login()
    assert client.post("/api/customer/logout", headers=c).status_code == 204
    assert client.get(session, headers=c).status_code == 401
    assert client.get(SUMMARY, headers=a).status_code == 200
    assert (
        client.post(
            "/api/auth/login?audience=customer", headers=c, json=buyer
        ).status_code
        == 200
    )
    start = security.time()
    monkeypatch.setattr(security, "time", lambda: start + 601)
    assert client.get(SUMMARY, headers=a).status_code == 401
    for path in (session, profile, "/api/customer/addresses", "/api/orders/mine"):
        r = client.get(path, headers=c)
        assert r.status_code == 200 and "set-cookie" not in r.headers
    monkeypatch.setattr(
        security, "time", lambda: start + settings.access_token_expire_minutes * 60
    )
    assert client.get(session, headers=c).status_code == 401
    assert client.get(profile, headers=c).status_code == 401
