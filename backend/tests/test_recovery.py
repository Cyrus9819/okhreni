"""Compatibility cases shared by SQLite and disposable PostgreSQL."""

import json
from pathlib import Path
from secrets import token_urlsafe

import pytest
from pydantic import ValidationError
from sqlalchemy import delete, insert, select, text, update

from app.models import AdminAccess, CatalogueEvent, Category, User
from app.schemas.product import ProductCreate, ProductPatch
from app.services import admin_access

ADMIN = "/api/admin/products"
PUBLIC = "/api/products"
EMAIL = "fixture@example.com"
VECTORS = json.loads(
    (Path(__file__).resolve().parents[2] / "frontend" / "product-names.json").read_text(
        encoding="utf8"
    )
)


def login(client, password):
    response = client.post(
        "/api/auth/login", json={"email": EMAIL, "password": password}
    )
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


@pytest.fixture
def admin(db, client):
    password = token_urlsafe(22)
    admin_access.provision(db, EMAIL, password)
    return login(client, password)


INVALID = [
    ("price_npr", 0),
    ("price_npr", -12),
    ("stock", -1),
    ("image_url", "/media/../invalid.jpg"),
    ("image_url", "https://example.invalid/file.jpg"),
    ("name", "\ufeff\ufeff"),
    ("name", "\u200d\u200c"),
    ("name", "  "),
    ("name", " Legacy "),
    ("slug", " Legacy slug "),
    ("slug", ""),
    ("description", "a" * 10001),
]


def historical(connection):
    connection.execute(
        text(
            "INSERT INTO categories (id,name,slug) VALUES (93,'Accessories','accessories')"
        )
    )
    rows = []
    for i in range(len(INVALID) + 2):
        row = dict(
            id=i + 1,
            name="Legacy",
            slug=f"legacy-{i}",
            description="Fixture",
            price_npr=7,
            stock=4,
            category_id=93,
            image_url="/media/example.jpg",
            is_active=True,
        )
        if i >= 2:
            field, value = INVALID[i - 2]
            row[field] = value
        rows.append(row)
    connection.execute(
        text("""
        INSERT INTO products (id,name,slug,description,price_npr,stock,category_id,image_url,is_active)
        VALUES (:id,:name,:slug,:description,:price_npr,:stock,:category_id,:image_url,:is_active)
    """),
        rows,
    )


@pytest.mark.parametrize("before_upgrade", [historical], indirect=True)
def test_legacy_recovery(db, client, admin, before_upgrade):
    public = client.get(PUBLIC)
    assert public.status_code == 200
    assert [p["id"] for p in public.json()] == [2, 1]
    assert client.get(PUBLIC + "?limit=1&offset=1").json() == public.json()[1:]
    response = client.get(ADMIN, headers=admin)
    assert response.status_code == 200
    rows = {p["id"]: p for p in response.json()}
    assert len(rows) == len(INVALID) + 2
    assert rows[1]["publication_issues"] == []
    for i, (field, value) in enumerate(INVALID, 3):
        url = f"{ADMIN}/{i}"
        assert client.get(f"{PUBLIC}/{i}").status_code == 404
        original = client.get(url, headers=admin).json()
        assert original == rows[i] and original[field] == value
        assert field in original["publication_issues"] and original["revision"] == 1
        assert (
            client.post(
                url + "/unpublish?expected_revision=1", headers=admin
            ).status_code
            == 200
        )
        assert (
            client.post(url + "/archive?expected_revision=1", headers=admin).status_code
            == 409
        )
        assert (
            client.post(url + "/publish?expected_revision=2", headers=admin).status_code
            == 422
        )
        assert (
            client.post(url + "/archive?expected_revision=2", headers=admin).status_code
            == 200
        )
        assert (
            client.delete(url + "?expected_revision=3", headers=admin).status_code
            == 200
        )
        archived = client.get(url, headers=admin).json()
        assert archived["archived_at"] and archived == dict(
            original, archived_at=archived["archived_at"], is_active=False, revision=3
        )
    events = db.scalars(select(CatalogueEvent).order_by(CatalogueEvent.id)).all()
    assert [(e.product_id, e.action) for e in events] == [
        (i, a) for i in range(3, len(rows) + 1) for a in ("unpublish", "archive")
    ]


@pytest.mark.parametrize("before_upgrade", [historical], indirect=True)
def test_direct_archive_and_explicit_repair(db, client, admin, before_upgrade):
    assert (
        client.delete(ADMIN + "/3?expected_revision=1", headers=admin).status_code
        == 200
    )
    assert client.get(ADMIN + "/3", headers=admin).json()["price_npr"] == 0
    repaired = client.patch(
        ADMIN + "/4?expected_revision=1", headers=admin, json={"price_npr": 5}
    )
    assert repaired.status_code == 200 and repaired.json()["publication_issues"] == []
    assert client.get(PUBLIC + "/4").json()["price_npr"] == 5
    assert (
        client.patch(
            ADMIN + "/5?expected_revision=1", headers=admin, json={"stock": 0}
        ).status_code
        == 422
    )


def test_product_names(db, client, admin):
    with db.begin():
        db.add(Category(id=93, name="Accessories", slug="accessories"))
    for i, (name, expected) in enumerate(VECTORS):
        body = dict(
            name=name,
            slug=f"fixture-{i}",
            price_npr=15,
            description="Fixture",
            category_id=93,
        )
        created = client.post(ADMIN, headers=admin, json=body)
        if expected is None:
            assert created.status_code == 422
            with pytest.raises(ValidationError):
                ProductPatch(name=name)
            with pytest.raises(ValidationError):
                ProductCreate(**body)
            continue
        assert created.status_code == 201
        product = created.json()
        assert product["name"] == ProductPatch(name=name).name == expected
        url = ADMIN + "/" + str(product["id"])
        assert (
            client.post(url + "/publish?expected_revision=1", headers=admin).status_code
            == 200
        )
        assert (
            client.patch(
                url + "?expected_revision=2",
                headers=admin,
                json={"name": "\ufeff\ufeff"},
            ).status_code
            == 422
        )
    assert [item["name"] for item in client.get(PUBLIC).json()] == [
        expected for _, expected in reversed(VECTORS) if expected is not None
    ]


def change_access(db, kind, restore, digest):
    if kind == "grant":
        if restore:
            db.execute(insert(AdminAccess).values(user_id=1, token_digest=digest))
        else:
            db.execute(delete(AdminAccess))
    elif kind == "role":
        db.execute(update(User).values(role="admin" if restore else "customer"))
    else:
        db.execute(update(User).values(is_active=restore))


@pytest.mark.parametrize("kind", ["disabled", "role", "grant"])
def test_no_session_revival(db, client, kind):
    password = token_urlsafe(24)
    admin_access.provision(db, EMAIL, password)
    original = login(client, password)
    assert client.get(ADMIN, headers=original).status_code == 200
    with db.begin():
        digest = db.scalar(select(AdminAccess.token_digest))
        assert digest
        change_access(db, kind, False, digest)
        assert db.scalar(select(AdminAccess.token_digest)) is None
    assert client.get(ADMIN, headers=original).status_code == 401
    assert client.get("/api/auth/me", headers=original).status_code == 401
    with db.begin():
        change_access(db, kind, True, digest)
        assert db.scalar(select(AdminAccess.token_digest)) is None
    assert client.get(ADMIN, headers=original).status_code == 401
    fresh = login(client, password)
    assert client.get(ADMIN, headers=fresh).status_code == 200
    assert client.get(ADMIN, headers=original).status_code == 401
    assert client.post("/api/auth/logout", headers=fresh).status_code == 204
    assert client.get(ADMIN, headers=fresh).status_code == 401


def historical_timestamps(connection):
    historical(connection)
    connection.execute(
        text("""
        INSERT INTO products (id,name,slug,price_npr,stock,created_at)
        VALUES (51,'Future','future',10,2,'infinity'),
               (52,'Past','past',10,2,'-infinity'),
               (53,'Extended','extended',10,2,'10000-01-01 12:00:00+00'),
               (54,'Ancient','ancient',10,2,'0001-01-01 12:00:00+00 BC')
    """)
    )


@pytest.mark.parametrize("db", ["postgres"], indirect=True)
@pytest.mark.parametrize("before_upgrade", [historical_timestamps], indirect=True)
def test_historical_timestamps(db, client, admin, before_upgrade):
    from datetime import datetime

    snapshot = text("SELECT id,created_at::text FROM products ORDER BY id")
    before = db.execute(snapshot).all()
    db.rollback()
    assert [item["id"] for item in client.get(PUBLIC).json()] == [2, 1]
    rows = {p["id"]: p for p in client.get(ADMIN, headers=admin).json()}
    assert datetime.fromisoformat(rows[1]["created_at"]).tzinfo is not None
    assert rows[51]["created_at"] == "infinity"
    assert rows[52]["created_at"] == "-infinity"
    for i in (51, 52, 53, 54):
        path = f"{ADMIN}/{i}"
        assert client.get(f"{PUBLIC}/{i}").status_code == 404
        assert client.get(path, headers=admin).json() == rows[i]
        assert "created_at" in rows[i]["publication_issues"]
        revision = 1
        if i % 2:
            result = client.post(f"{path}/unpublish?expected_revision=1", headers=admin)
            assert result.status_code == 200 and result.json()["revision"] == 2
            revision = 2
        assert (
            client.post(
                f"{path}/archive?expected_revision={revision}", headers=admin
            ).status_code
            == 200
        )
        recovered = client.get(path, headers=admin).json()
        assert recovered["revision"] == revision + 1
        assert recovered["archived_at"] and not recovered["is_active"]
        assert recovered["created_at"] == rows[i]["created_at"]
    assert db.execute(snapshot).all() == before
    assert db.scalars(
        select(CatalogueEvent.action).order_by(CatalogueEvent.id)
    ).all() == ["unpublish", "archive", "archive", "unpublish", "archive", "archive"]
