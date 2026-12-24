from concurrent.futures import ThreadPoolExecutor
from secrets import token_urlsafe
from threading import Barrier

from app.models import Category, InventoryMovement, Product, User
from app.schemas.inventory import Adjustment
from app.services import admin_access, inventory
from sqlalchemy import select
from sqlalchemy.orm import Session

BASE = "/api/admin/inventory"
HISTORY = BASE + "/movements"
CHANGE = BASE + "/1/adjustments"
LIMIT = BASE + "/1/threshold"


def setup(db):
    password = token_urlsafe(24)
    admin_access.provision(db, "admin@example.com", password)
    with db.begin():
        db.add(Category(id=2, name="Accessories", slug="accessories"))
        db.add(
            Product(
                id=1,
                name="Test item",
                slug="test-item",
                price_npr=20,
                stock=10,
                category_id=2,
            )
        )
    return password


def test_stock(client, db):
    password = setup(db)

    def login(path, body):
        return {
            "Authorization": "Bearer "
            + client.post("/api/auth/" + path, json=body).json()["access_token"]
        }

    h = login("login", dict(email="admin@example.com", password=password))
    person = login(
        "register",
        dict(
            email="person@example.com",
            password=token_urlsafe(22),
            full_name="Test user",
        ),
    )
    body = dict(kind="increase", quantity=2, reason="Delivery")
    for headers, code in [({}, 401), (person, 403)]:
        for method, url in [
            ("GET", BASE),
            ("GET", HISTORY),
            ("POST", CHANGE),
            ("PUT", LIMIT),
        ]:
            assert (
                client.request(method, url, headers=headers, json=body).status_code
                == code
            )

    def adjust(**change):
        return client.post(CHANGE, headers=h, json=body | change)

    def rows(params):
        return client.get(BASE + "?" + params, headers=h).json()

    assert rows("status=in&q=item&category=accessories")[0]["stock"] == 10
    assert not rows("status=low") and not rows("q=missing")
    for invalid in [
        dict(kind="decrease", quantity=11),
        dict(quantity=True),
        dict(quantity=-1),
        dict(quantity=0),
        dict(reason=" "),
        dict(quantity=1.5),
        dict(kind="order"),
        dict(kind="set"),
    ]:
        assert adjust(**invalid).status_code == 422
    assert adjust(kind="set", expected_stock=9).status_code == 409
    assert client.get(HISTORY, headers=h).json() == []
    assert adjust().json()["after_qty"] == 12
    assert adjust(expected_stock=10).status_code == 409
    assert adjust(kind="decrease", quantity=4).json()["after_qty"] == 8
    assert (
        client.put(LIMIT, headers=h, json={"low_stock_threshold": 8}).status_code == 200
    )
    assert rows("status=low")[0]["last_adjusted"]
    assert adjust(kind="set", quantity=0, expected_stock=8).json()["after_qty"] == 0
    assert rows("status=out")[0]["stock"] == 0
    history = client.get(HISTORY + "?product_id=1&sort=asc", headers=h).json()
    assert [(m["before_qty"], m["delta"], m["after_qty"]) for m in history] == [
        (10, 2, 12),
        (12, -4, 8),
        (8, -8, 0),
    ]
    assert all(m["actor_id"] == 1 and m["reason"] == "Delivery" for m in history)
    assert client.get(HISTORY + "?kind=set&limit=1", headers=h).json() == [history[2]]
    for method in ["PATCH", "DELETE", "PUT"]:
        assert client.request(method, HISTORY + "/1", headers=h).status_code in (
            404,
            405,
        )


def test_postgres_adjustments(postgres_workers):
    with Session(postgres_workers) as db:
        setup(db)
        actor = db.scalar(select(User.id))
    start = Barrier(2)

    def run(change):
        with Session(postgres_workers) as db:
            db.connection()
            start.wait(timeout=5)
            inventory.adjust(
                db,
                1,
                Adjustment(kind=change[0], quantity=change[1], reason="Test"),
                actor,
            )

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(run, [("increase", 5), ("decrease", 3)]))
    with Session(postgres_workers) as db:
        a, b = db.scalars(select(InventoryMovement).order_by(InventoryMovement.id))
        assert a.before_qty == 10 and a.after_qty == b.before_qty
        assert b.after_qty == db.get(Product, 1).stock == 12
        assert {a.delta, b.delta} == {5, -3}


def test_failed_movement_insert_rolls_back_stock(db):
    import pytest
    from sqlalchemy.exc import IntegrityError

    setup(db)
    with pytest.raises(IntegrityError):
        inventory.adjust(
            db, 1, Adjustment(kind="increase", quantity=3, reason="Missing actor"), 999
        )
    assert db.get(Product, 1).stock == 10
    assert db.scalar(select(InventoryMovement)) is None
