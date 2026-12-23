from datetime import datetime, timezone
from secrets import token_urlsafe

import pytest
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import AdminAccess, CatalogueEvent, Category, Product, User
from app.services import admin_access
from app.services.catalog import save
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

ADMIN = "/api/admin/products"
PUBLIC = "/api/products"
LOGIN = "/api/auth/login"
EMAIL = "operator@example.com"
DRAFT = {"name": "Test fixture", "price_npr": 123, "slug": "test-fixture"}


def credentials(client, password):
    response = client.post(LOGIN, json={"email": EMAIL, "password": password})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert "hashed_password" not in response.json()["user"]
    return {"Authorization": "Bearer " + response.json()["access_token"]}


@pytest.fixture
def authorized(db, client):
    password = token_urlsafe(24)
    admin_access.provision(db, EMAIL, password)
    return credentials(client, password)


def test_admin_lifecycle(db, client, authorized):
    with db.begin():
        db.add_all(
            [
                Category(id=93, name="Accessories", slug="accessories"),
                Category(id=47, name="Training Equipment", slug="training-equipment"),
            ]
        )
    response = client.post(ADMIN, headers=authorized, json=DRAFT)
    assert response.status_code == 201
    draft = response.json()
    assert not draft["is_active"] and draft["stock"] == 0
    url = f"{ADMIN}/{draft['id']}"
    public = f"{PUBLIC}/{draft['id']}"
    assert client.get(ADMIN, headers=authorized).json() == [draft]
    assert client.get(url).status_code == 401
    assert client.get(public).status_code == 404
    assert (
        client.post(
            url + "/publish", params={"expected_revision": 1}, headers=authorized
        ).status_code
        == 422
    )
    for invalid in (47, 999):
        assert (
            client.patch(
                url,
                params={"expected_revision": 1},
                headers=authorized,
                json={"category_id": invalid},
            ).status_code
            == 422
        )
    edits = {
        "category_id": 93,
        "description": "Approved fixture",
        "image_url": "/media/test.webp",
    }
    assert (
        client.patch(
            url, json=edits, params={"expected_revision": 1}, headers=authorized
        ).status_code
        == 200
    )
    assert draft["revision"] == 1
    assert client.get(url, headers=authorized).json()["revision"] == 2
    assert (
        client.patch(url, headers=authorized, json={"name": "Stale"}).status_code == 422
    )
    for method, path in [
        ("PATCH", ""),
        ("PUT", ""),
        ("DELETE", ""),
        ("POST", "/archive"),
        ("POST", "/publish"),
        ("POST", "/unpublish"),
    ]:
        assert (
            client.request(
                method,
                url + path,
                params={"expected_revision": 1},
                headers=authorized,
                json=DRAFT,
            ).status_code
            == 409
        )
    assert (
        client.post(url + "/unpublish?expected_revision=2", headers=authorized).json()[
            "revision"
        ]
        == 2
    )
    assert (
        client.post(
            url + "/publish", params={"expected_revision": 2}, headers=authorized
        ).status_code
        == 200
    )
    assert (
        client.post(url + "/publish?expected_revision=3", headers=authorized).json()[
            "revision"
        ]
        == 3
    )
    assert client.get(public).json() == {
        **DRAFT,
        **edits,
        "stock": 0,
        "id": draft["id"],
        "is_active": True,
    }
    assert client.get(PUBLIC + "?category=accessories").json() == [
        client.get(public).json()
    ]
    assert client.get(ADMIN + "?status=draft", headers=authorized).json() == []
    assert (
        client.patch(
            url,
            json={"category_id": None},
            params={"expected_revision": 3},
            headers=authorized,
        ).status_code
        == 422
    )
    assert client.get(public).json()["category_id"] == 93
    assert (
        client.post(
            url + "/unpublish", params={"expected_revision": 3}, headers=authorized
        ).status_code
        == 200
    )
    assert client.get(public).status_code == 404
    assert (
        client.put(
            url,
            json={**DRAFT, "name": "Updated"},
            params={"expected_revision": 4},
            headers=authorized,
        ).json()["name"]
        == "Updated"
    )
    assert (
        client.post(
            url + "/publish", params={"expected_revision": 5}, headers=authorized
        ).status_code
        == 200
    )
    assert (
        client.post(
            url + "/archive", params={"expected_revision": 6}, headers=authorized
        ).status_code
        == 200
    )
    assert (
        client.delete(
            url, params={"expected_revision": 7}, headers=authorized
        ).status_code
        == 200
    )
    assert client.get(public).status_code == 404
    assert client.get(PUBLIC).json() == []
    assert client.get(url, headers=authorized).json()["archived_at"]
    assert (
        client.get(ADMIN + "?status=archived", headers=authorized).json()[0]["id"]
        == draft["id"]
    )
    assert (
        client.patch(
            url, json=edits, params={"expected_revision": 7}, headers=authorized
        ).status_code
        == 409
    )
    assert (
        client.post(
            url + "/publish", params={"expected_revision": 7}, headers=authorized
        ).status_code
        == 409
    )
    events = db.scalars(select(CatalogueEvent).order_by(CatalogueEvent.id)).all()
    assert [e.action for e in events] == [
        "create",
        "edit",
        "publish",
        "unpublish",
        "edit",
        "publish",
        "archive",
    ]
    assert all(e.actor_id == db.scalar(select(User.id)) for e in events)


def test_validation_duplicates_and_filters(client, authorized):
    for invalid in [
        {"price_npr": 0},
        {"price_npr": 1.2},
        {"price_npr": True},
        {"price_npr": 2**31},
        {"stock": 5},
        {"is_active": True},
        {"archived_at": None},
        {"slug": "Invalid Slug"},
        {"slug": "bad--slug"},
        {"name": "  "},
        {"name": "a\x00b"},
        {"category_id": 0},
        {"image_url": "https://other.invalid/x.jpg"},
        {"image_url": "//other.invalid/a"},
        {"image_url": "/media/../private.png"},
        {"image_url": "/media/a.svg"},
    ]:
        assert (
            client.post(
                ADMIN, json={**DRAFT, **invalid}, headers=authorized
            ).status_code
            == 422
        )
    a = client.post(ADMIN, json=DRAFT, headers=authorized).json()
    assert client.post(ADMIN, json=DRAFT, headers=authorized).status_code == 409
    b = client.post(
        ADMIN, json={**DRAFT, "slug": "other", "name": "Other"}, headers=authorized
    ).json()
    url = f"{ADMIN}/{b['id']}"
    assert (
        client.patch(
            url,
            json={"slug": a["slug"], "name": "Lost"},
            params={"expected_revision": 1},
            headers=authorized,
        ).status_code
        == 409
    )
    assert client.get(url, headers=authorized).json() == b
    for invalid in [
        {},
        {"stock": 1},
        {"name": None},
        {"price_npr": None},
        {"slug": " "},
        {"description": None},
    ]:
        assert (
            client.patch(
                url, json=invalid, params={"expected_revision": 1}, headers=authorized
            ).status_code
            == 422
        )
    assert client.get(ADMIN + "?q=Oth&status=draft", headers=authorized).json() == [b]
    assert client.get(ADMIN + "?limit=1&offset=1", headers=authorized).json() == [a]
    assert client.get(ADMIN + "?status=unknown", headers=authorized).status_code == 422
    assert client.get(ADMIN + "/9999", headers=authorized).status_code == 404
    assert client.get(PUBLIC + "?offset=-1").status_code == 422
    assert client.get(PUBLIC + "?limit=101").status_code == 422
    assert client.get(PUBLIC + "?q=%00").status_code == 422
    assert client.get(PUBLIC).json() == []


def test_protection(db, client):
    with db.begin():
        customer = User(
            email="person@example.com",
            full_name="Fixture",
            hashed_password=hash_password(token_urlsafe(20)),
        )
        db.add(customer)
        db.flush()
        token = create_access_token(str(customer.id))
    for method, path in [
        ("GET", ""),
        ("GET", "/1"),
        ("POST", ""),
        ("PATCH", "/1"),
        ("PUT", "/1"),
        ("DELETE", "/1"),
        ("POST", "/1/archive"),
        ("POST", "/1/publish"),
        ("POST", "/1/unpublish"),
    ]:
        assert client.request(method, ADMIN + path, json=DRAFT).status_code == 401
        assert (
            client.request(
                method,
                ADMIN + path,
                json=DRAFT,
                headers={"Authorization": "Bearer " + token},
            ).status_code
            == 403
        )
    for invalid in [
        "malformed",
        create_access_token("abc"),
        create_access_token("9" * 50),
    ]:
        assert (
            client.get(
                ADMIN, headers={"Authorization": "Bearer " + invalid}
            ).status_code
            == 401
        )
    assert (
        client.post(
            "/api/auth/logout", headers={"Authorization": "Bearer " + token}
        ).status_code
        == 403
    )
    with pytest.raises(ValueError):
        admin_access.provision(db, "person@example.com", token_urlsafe(20), rotate=True)


def test_admin_authentication(db, client):
    password = token_urlsafe(25)
    with db.begin():
        user = User(
            email=EMAIL,
            full_name="Legacy",
            role="admin",
            hashed_password=hash_password(password),
        )
        db.add(user)
        db.flush()
        user_id = user.id
    login = {"email": EMAIL, "password": password}
    # Even a matching pre-migration password or a correctly signed legacy JWT is insufficient.
    denied = client.post(LOGIN, json=login)
    assert denied.status_code == 401
    assert (
        client.post(LOGIN, json={**login, "email": "absent@example.com"}).json()
        == denied.json()
    )
    assert (
        client.get(
            ADMIN,
            headers={"Authorization": "Bearer " + create_access_token(str(user_id))},
        ).status_code
        == 401
    )
    with pytest.raises(ValueError):
        admin_access.provision(db, EMAIL, password)
    with pytest.raises(ValueError):
        admin_access.provision(db, EMAIL, token_urlsafe(5), rotate=True)
    admin_access.provision(db, EMAIL, password, rotate=True)
    assert (
        client.post(LOGIN, json={**login, "password": token_urlsafe(25)}).status_code
        == 401
    )
    invalid = client.post(LOGIN, json={**login, "role": "admin"})
    assert invalid.status_code == 422 and password not in invalid.text
    first = credentials(client, password)
    second = credentials(client, password)
    assert first != second
    assert client.get(ADMIN, headers=first).status_code == 401
    assert client.get(ADMIN, headers=second).status_code == 200
    assert client.post("/api/auth/logout", headers=second).status_code == 204
    assert client.get(ADMIN, headers=second).status_code == 401
    assert db.get(AdminAccess, user_id).token_digest is None
    assert db.get(User, user_id).hashed_password != password


def test_disabled_and_rotation(db, client, authorized):
    password = token_urlsafe(24)
    admin_access.provision(db, EMAIL, password, rotate=True)
    assert client.get(ADMIN, headers=authorized).status_code == 401
    active = credentials(client, password)
    with db.begin():
        db.scalar(select(User)).is_active = False
    assert client.get(ADMIN, headers=active).status_code == 401
    assert (
        client.post(LOGIN, json={"email": EMAIL, "password": password}).status_code
        == 401
    )


def test_rate_limits(db, client, monkeypatch):
    monkeypatch.setattr(admin_access, "login_window", lambda: 101)
    for _ in range(8):
        admin_access.throttle(db, "testclient", EMAIL)
    result = client.post(LOGIN, json={"email": EMAIL, "password": token_urlsafe(20)})
    assert result.status_code == 429 and 1 <= int(result.headers["retry-after"]) <= 60
    from app.models import LoginBucket

    assert db.get(LoginBucket, admin_access.bucket_key("ip:testclient")).attempts == 9
    db.rollback()
    for i in range(21):
        admin_access.throttle(db, "testclient", f"{i}@example.com")
    with pytest.raises(HTTPException) as error:
        admin_access.throttle(db, "testclient", "different@example.com")
    assert error.value.status_code == 429
    assert db.get(LoginBucket, admin_access.bucket_key("ip:testclient")).attempts == 30
    assert db.get(LoginBucket, admin_access.bucket_key("email:" + EMAIL)).attempts == 8
    db.rollback()
    monkeypatch.setattr(admin_access, "login_window", lambda: 102)
    admin_access.throttle(db, "testclient", EMAIL)


def test_atomic_audit_and_archive_constraint(db):
    product = Product(name="Example", slug="example", price_npr=10, is_active=False)
    with pytest.raises(HTTPException) as error:
        save(db, product, 9999, "create")
    assert error.value.status_code == 409
    assert db.scalar(select(Product)) is None
    db.rollback()
    with pytest.raises(IntegrityError):
        with db.begin():
            db.add(
                Product(
                    name="Example",
                    slug="example",
                    price_npr=10,
                    is_active=True,
                    archived_at=datetime.now(timezone.utc),
                )
            )


def test_openapi_and_browser(client):
    schema = app.openapi()
    assert all(
        op["security"]
        for path, methods in schema["paths"].items()
        if path.startswith(ADMIN)
        for op in methods.values()
    )
    response = client.options(
        ADMIN,
        headers={
            "Origin": "https://unknown.invalid",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def insert_legacy(connection):
    connection.exec_driver_sql(
        "INSERT INTO categories (id,name,slug) VALUES (79,'Training Equipment','training-equipment')"
    )
    connection.exec_driver_sql("""
        INSERT INTO products (id,category_id,name,slug,price_npr,stock,is_active)
        VALUES (73,79,'Existing','existing',42,7,true),(83,NULL,'Hidden','hidden',52,9,false)
    """)


@pytest.mark.parametrize("before_upgrade", [insert_legacy], indirect=True)
def test_migration_preserves_visibility_and_assignments(db, client, before_upgrade):
    assert client.get(PUBLIC).json() == [
        {
            "id": 73,
            "category_id": 79,
            "name": "Existing",
            "slug": "existing",
            "price_npr": 42,
            "stock": 7,
            "is_active": True,
            "description": "",
            "image_url": None,
        }
    ]
    assert client.get(PUBLIC + "/83").status_code == 404
    hidden = db.get(Product, 83)
    assert (hidden.category_id, hidden.price_npr, hidden.stock, hidden.archived_at) == (
        None,
        52,
        9,
        None,
    )


def test_expired_admin_even_with_matching_digest(db, client, authorized):
    from app.core.config import settings
    from jose import jwt

    with db.begin():
        grant = db.scalar(select(AdminAccess))
        expired = jwt.encode(
            {"sub": str(grant.user_id), "exp": 1, "admin_session": True},
            settings.secret_key,
            algorithm="HS256",
        )
        grant.token_digest = admin_access.fingerprint(expired)
    assert (
        client.get(ADMIN, headers={"Authorization": "Bearer " + expired}).status_code
        == 401
    )


def test_login_errors_and_registration_role(db, client):
    pw = token_urlsafe(24)
    failed = client.post(LOGIN, json={"email": EMAIL, "password": pw + "\x00"})
    assert failed.status_code == 401
    assert pw not in failed.text
    result = client.post(
        "/api/auth/register",
        json={
            "email": EMAIL,
            "password": pw,
            "full_name": "Test user",
            "role": "admin",
        },
    )
    assert result.status_code == 201
    assert result.json()["user"]["role"] == "customer"
    assert (
        client.get(
            ADMIN, headers={"Authorization": "Bearer " + result.json()["access_token"]}
        ).status_code
        == 403
    )
    assert db.scalar(select(AdminAccess)) is None


def test_configuration_guards():
    from app.core.config import Settings
    from pydantic import ValidationError

    for origin in ("*", "null", "https://*.example.com"):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, cors_origins=origin)
    weak = token_urlsafe(10)
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, secret_key=weak)
    assert weak not in str(error.value)


def test_admin_provisioning_input_protections(db):
    for invalid in (" " * 20, "長" * 25, token_urlsafe(16) + "\x00"):
        with pytest.raises(ValueError):
            admin_access.provision(db, EMAIL, invalid)
    assert db.scalar(select(User)) is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("slug", " example "),
        ("image_url", " /media/test.jpg "),
        ("image_url", "/media/../test.jpg"),
        ("name", " Padded"),
        ("description", "Legacy "),
    ],
)
def test_legacy_publication(db, client, authorized, field, value):
    with db.begin():
        db.add(Category(id=93, name="Accessories", slug="accessories"))
        data = {
            **DRAFT,
            "category_id": 93,
            "description": "Fixture",
            "image_url": "/media/test.jpg",
        }
        item = Product(**{**data, field: value}, is_active=False)
        db.add(item)
        db.flush()
        url = f"{ADMIN}/{item.id}"
    rejected = client.post(url + "/publish?expected_revision=1", headers=authorized)
    assert rejected.status_code == 422
    row = client.get(url, headers=authorized).json()
    assert row[field] == value and not row["is_active"] and row["revision"] == 1
    assert db.scalar(select(CatalogueEvent)) is None
    db.rollback()
    assert (
        client.patch(
            url + "?expected_revision=1", headers=authorized, json={field: data[field]}
        ).status_code
        == 200
    )
    assert (
        client.post(
            url + "/publish?expected_revision=2", headers=authorized
        ).status_code
        == 200
    )
