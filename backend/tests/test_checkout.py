from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier

import pytest
from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.models import (
    Address,
    CartItem,
    InventoryMovement,
    Order,
    OrderItem,
    Product,
    Reservation,
    User,
)
from app.schemas.inventory import Adjustment
from app.schemas.order import OrderCreate
from app.services import availability, cart, inventory, orders

C = "/api/cart"
START = C + "/checkout"
ITEM = C + "/items/1"
ORDERS = "/api/orders"


def headers(i):
    return {"Authorization": "Bearer " + create_access_token(str(i))}


def setup(db):
    with db.begin():
        for i in (1, 2):
            db.add(
                User(
                    id=i,
                    email=f"buyer{i}@example.com",
                    full_name="Test",
                    hashed_password="disabled",
                )
            )
        db.add(Product(id=1, name="Fixture", price_npr=80, slug="fixture", stock=3))
        db.flush()
        for i in (1, 2):
            db.add(
                Address(
                    id=i,
                    user_id=i,
                    recipient="Test recipient",
                    phone="9812345678",
                    province="Bagmati",
                    district="Kathmandu",
                    municipality="Kathmandu",
                    ward=1,
                    locality="Test lane",
                    instructions="",
                    is_default=True,
                )
            )


def test_cart(client, db, monkeypatch):
    setup(db)
    a, b = headers(1), headers(2)
    assert client.get(C).status_code == 401
    assert client.get(C, headers=a).json()["items"] == []
    for quantity in [0, 31, False, 1.2, -1]:
        assert (
            client.post(ITEM, json=dict(quantity=quantity), headers=a).status_code
            == 422
        )
    assert (
        client.post(ITEM, json=dict(quantity=1, price_npr=1), headers=a).status_code
        == 422
    )
    assert client.post(ITEM, json=dict(quantity=4), headers=a).status_code == 409
    for h in (a, b):
        assert client.post(ITEM, json=dict(quantity=1), headers=h).status_code == 200
    assert (
        client.put(ITEM, json=dict(quantity=3), headers=a).json()["subtotal_npr"] == 240
    )
    assert client.get(C, headers=b).json()["items"][0]["quantity"] == 1
    assert client.get("/api/products/1").json()["stock"] == 3
    t = availability.now()
    monkeypatch.setattr(availability, "now", lambda: t)
    hold = client.post(START, headers=a).json()
    t += 1
    assert client.post(START, headers=a).json()["expires"] == hold["expires"]
    assert client.get("/api/products/1").json()["stock"] == 0
    assert client.post(START, headers=b).status_code == 409
    with db.begin():
        assert db.get(Product, 1).stock == 3
        assert inventory.overview(db, None, None, None, 0, 20)[0]["available"] == 0
    with pytest.raises(HTTPException):
        inventory.adjust(
            db, 1, Adjustment(kind="decrease", quantity=1, reason="Test"), 1
        )
    order = dict(reservation_id=hold["reservation_id"], address_id=1)
    assert client.post(ORDERS, headers=b, json=order).status_code == 404
    assert (
        client.post(ORDERS, headers=a, json=order | dict(address_id=2)).status_code
        == 404
    )
    t = hold["expires"]
    assert client.post(ORDERS, headers=a, json=order).status_code == 409
    assert client.get("/api/products/1").json()["stock"] == 3
    other = client.post(START, headers=b)
    assert other.status_code == 200
    assert (
        client.delete(
            START, headers=b, params={"reservation_id": hold["reservation_id"]}
        ).status_code
        == 409
    )
    assert (
        client.delete(
            START, headers=b, params={"reservation_id": other.json()["reservation_id"]}
        ).json()["reservation_id"]
        is None
    )
    assert client.delete(ITEM, headers=b).json()["items"] == []
    fresh = client.post(START, headers=a).json()
    assert fresh["reservation_id"] != hold["reservation_id"]
    assert (
        client.put(ITEM, headers=a, json={"quantity": 2}).json()["reservation_id"]
        is None
    )
    assert client.delete(C, headers=a).json()["items"] == []
    assert client.post(START, headers=a).status_code == 409


@pytest.mark.parametrize(
    "change",
    [
        dict(price_npr=81),
        dict(is_active=False),
        dict(is_active=False, archived_at=datetime.now(timezone.utc)),
    ],
)
def test_changed(client, db, change):
    setup(db)
    a = headers(1)
    client.post(ITEM, json=dict(quantity=1), headers=a)
    rid = client.post(START, headers=a).json()["reservation_id"]
    with db.begin():
        db.execute(update(Product).values(**change))
    assert (
        client.post(
            ORDERS, json=dict(reservation_id=rid, address_id=1), headers=a
        ).status_code
        == 409
    )
    assert db.scalar(select(Order)) is None
    assert db.get(Product, 1).stock == 3


def test_atomic(db, client, monkeypatch):
    setup(db)
    a = headers(1)
    client.post(ITEM, json=dict(quantity=2), headers=a)
    rid = client.post(START, headers=a).json()["reservation_id"]
    data = OrderCreate(reservation_id=rid, address_id=1)
    from app.schemas.auth import AddressIn

    with db.begin():
        old = AddressIn.model_validate(db.get(Address, 1), from_attributes=True)
    stale = data.model_dump() | {"reviewed_address": old.model_dump() | {"ward": 3}}
    assert client.post(ORDERS, headers=a, json=stale).status_code == 409
    original = orders.record_locked

    def fail(session, *args, **kwargs):
        original(session, *args, **kwargs)
        session.flush()
        raise RuntimeError("forced")

    with monkeypatch.context() as m:
        m.setattr(orders, "record_locked", fail)
        with pytest.raises(RuntimeError):
            orders.create_order(db, 1, data)
    with db.begin():
        assert (
            db.get(Product, 1).stock == 3 and db.get(Reservation, rid).state == "active"
        )
        assert db.scalar(select(CartItem)).quantity == 2
        for model in (Order, OrderItem, InventoryMovement):
            assert db.scalar(select(model)) is None
    result = client.post(ORDERS, headers=a, json=data.model_dump()).json()
    assert result["delivery_pending"] and result["payment_status"] == "unpaid"
    assert result["subtotal_npr"] == 160 and "Test lane" in result["delivery_address"]
    assert client.get(C, headers=a).json()["items"] == []
    with db.begin():
        db.execute(update(Address).values(locality="Changed"))
        db.execute(update(Product).values(price_npr=45, name="Changed"))
    assert client.post(ORDERS, headers=a, json=data.model_dump()).json() == result


def test_postgres_competing_checkouts(postgres_workers):
    with Session(postgres_workers) as db:
        setup(db)
        with db.begin():
            db.add_all([CartItem(user_id=i, product_id=1, quantity=3) for i in (1, 2)])

    def race(action):
        start = Barrier(2)

        def run(i):
            with Session(postgres_workers) as db:
                db.connection()
                start.wait(timeout=5)
                return action(db, i)

        with ThreadPoolExecutor(2) as pool:
            return list(pool.map(run, (1, 2)))

    def reserve(db, i):
        try:
            return i, cart.begin(db, i)["reservation_id"]
        except HTTPException as error:
            assert error.status_code == 409
            return None

    [(uid, rid)] = filter(None, race(reserve))
    data = OrderCreate(reservation_id=rid, address_id=uid)
    ids = race(lambda db, i: orders.create_order(db, uid, data).id)
    assert ids[0] == ids[1]
    with Session(postgres_workers) as db:
        assert db.get(Product, 1).stock == 0
        assert db.scalars(select(Order)).one().id == ids[0]
        assert db.scalars(select(OrderItem)).one().quantity == 3
        movement = db.scalars(select(InventoryMovement)).one()
        assert (
            movement.order_id == ids[0]
            and movement.actor_id is None
            and movement.delta == -3
        )


def test_extension_and_logout(db, client, monkeypatch):
    from secrets import token_urlsafe

    from app.core.security import hash_password

    setup(db)
    password = token_urlsafe(24)
    with db.begin():
        db.get(User, 1).hashed_password = hash_password(password)

    def login():
        response = client.post(
            "/api/auth/login?audience=customer",
            json=dict(email="buyer1@example.com", password=password),
        )
        return {"Authorization": "Bearer " + response.json()["access_token"]}

    a = login()
    t = availability.now()
    monkeypatch.setattr(availability, "now", lambda: t)
    client.post(ITEM, json={"quantity": 3}, headers=a)
    hold = client.post(START, headers=a).json()

    def extend(h, expiry):
        return client.post(
            START + "/extend",
            headers=h,
            json=dict(reservation_id=hold["reservation_id"], expected_expires=expiry),
        )

    expiry = hold["expires"]
    t = expiry - 30
    assert extend(headers(2), expiry).status_code == 409
    renewed = extend(a, expiry)
    assert renewed.json()["expires"] == expiry + 600
    assert extend(a, expiry).status_code == 409
    assert extend(a, expiry + 600).status_code == 409
    assert client.post("/api/customer/logout", headers=a).status_code == 204
    t += 299
    a = login()
    assert client.get(C, headers=a).json()["expires"] == expiry + 600
    t = expiry + 599
    assert extend(a, expiry + 600).json()["expires"] == expiry + 1200
    assert client.post("/api/customer/logout", headers=a).status_code == 204
    t += 300
    assert client.get("/api/products/1").json()["stock"] == 3
    a = login()
    result = client.get(C, headers=a).json()
    assert result["reservation_id"] is None and result["items"][0]["quantity"] == 3
    assert extend(a, expiry + 1200).status_code == 409


def test_guest_merge(db, client):
    from uuid import uuid4

    setup(db)
    a, b = headers(1), headers(2)
    url = C + "/merge"
    line = dict(product_id=1, quantity=1)
    body = dict(merge_id=str(uuid4()), items=[line, line])
    assert client.post(url, json=body).status_code == 401
    for bad in [
        dict(quantity=31),
        dict(quantity=False),
        dict(stock=9),
        dict(price_npr=1),
    ]:
        assert (
            client.post(
                url, headers=a, json=body | dict(items=[line | bad])
            ).status_code
            == 422
        )

    def merge(payload):
        result = client.post(url, headers=a, json=payload)
        assert result.status_code == 200
        return result.json()["skipped"]

    assert merge(body) == merge(body) == 0
    assert client.get(C, headers=a).json()["subtotal_npr"] == 160
    assert client.post(url, headers=b, json=body).status_code == 409
    assert client.get(C, headers=b).json()["items"] == []
    assert client.get("/api/products/1").json()["stock"] == 3
    with db.begin():
        db.add(
            Product(
                id=2,
                name="Hidden",
                slug="hidden",
                stock=4,
                price_npr=10,
                is_active=False,
            )
        )
    limited = dict(
        merge_id=str(uuid4()),
        items=[
            line,
            line,
            dict(product_id=2, quantity=1),
            dict(product_id=99, quantity=2),
        ],
    )
    assert merge(limited) == merge(limited) == 4
    assert client.get(C, headers=a).json()["items"][0]["quantity"] == 3
    with db.begin():
        db.get(Product, 1).stock = 50
    assert (
        merge(dict(merge_id=str(uuid4()), items=[dict(product_id=1, quantity=30)])) == 3
    )
    assert client.get(C, headers=a).json()["items"][0]["quantity"] == 30
    assert db.scalar(select(Reservation)) is None
    assert db.scalar(select(InventoryMovement)) is None


def test_postgres_reservation_vs_adjustment(postgres_workers):
    with Session(postgres_workers) as db:
        setup(db)
        with db.begin():
            db.add(CartItem(user_id=1, product_id=1, quantity=3))
    start = Barrier(2)

    def run(reserve):
        with Session(postgres_workers) as db:
            db.connection()
            start.wait(timeout=5)
            try:
                if reserve:
                    cart.begin(db, 1)
                else:
                    inventory.adjust(
                        db,
                        1,
                        Adjustment(
                            kind="decrease",
                            quantity=1,
                            reason="Count correction",
                            expected_stock=3,
                        ),
                        2,
                    )
                return True
            except HTTPException as err:
                assert err.status_code == 409
                return False

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(run, [True, False])) == 1
    with Session(postgres_workers) as db:
        held = availability.counts(db, [1]).get(1, 0)
        assert (db.get(Product, 1).stock, held) in {(3, 3), (2, 0)}
        assert len(db.scalars(select(InventoryMovement)).all()) == int(held == 0)
