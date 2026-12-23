"""Order acceptance must agree with the public catalogue under a row lock."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from time import monotonic, sleep

import pytest
from app.core.security import create_access_token
from app.models import Address, CartItem, Order, OrderItem, Product, User
from app.schemas.order import OrderCreate
from app.services.cart import begin
from app.services.orders import create_order
from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session


def customer():
    return User(
        id=1,
        email="customer@example.com",
        full_name="Fixture",
        hashed_password="disabled",
    )


def product(i, **changes):
    return Product(
        **{
            "id": i,
            "name": f"Fixture {i}",
            "slug": f"fixture-{i}",
            "price_npr": 20,
            "stock": 3,
            "is_active": True,
            **changes,
        }
    )


def address():
    return Address(
        user_id=1,
        id=1,
        recipient="Test user",
        phone="9812345678",
        province="Bagmati",
        district="Kathmandu",
        municipality="Kathmandu",
        ward=1,
        locality="Test",
        instructions="",
        is_default=True,
    )


def snapshot(db):
    return (
        db.execute(select(Product.id, Product.stock).order_by(Product.id)).all(),
        db.scalars(select(Order.id)).all(),
        db.scalars(select(OrderItem.id)).all(),
    )


def test_order_eligibility(db, client):
    invalid = [
        dict(price_npr=0),
        dict(price_npr=-5),
        dict(stock=-1),
        dict(image_url="/media/../invalid.jpg"),
        dict(name="\ufeff\ufeff"),
        dict(slug="bad slug"),
        dict(description="x" * 10001),
        dict(is_active=False),
        dict(is_active=False, archived_at=datetime.now(timezone.utc)),
    ]
    with db.begin():
        db.add_all(
            [customer(), product(1), product(2, stock=0), product(3, price_npr=30)]
        )
        for i, values in enumerate(invalid, 10):
            db.add(product(i, **values))
        if db.get_bind().dialect.name == "postgresql":
            db.execute(
                text(
                    "INSERT INTO products (id,name,slug,price_npr,stock,created_at) VALUES (99,'Infinite','infinite',20,3,'infinity')"
                )
            )
    headers = {"Authorization": "Bearer " + create_access_token("1")}

    with db.begin():
        db.add(address())
    assert (
        client.post(
            "/api/orders",
            headers=headers,
            json={
                "items": [{"product_id": 1, "quantity": 1}],
                "payment_method": "cod",
                "customer_phone": "9812345678",
                "delivery_address": "Test address",
            },
        ).status_code
        == 422
    )

    def order(*ids):
        client.delete("/api/cart", headers=headers)
        for i in ids:
            response = client.post(
                f"/api/cart/items/{i}", headers=headers, json={"quantity": 1}
            )
            if response.status_code != 200:
                return response
        rid = client.post("/api/cart/checkout", headers=headers).json()[
            "reservation_id"
        ]
        return client.post(
            "/api/orders",
            headers=headers,
            json={"reservation_id": rid, "address_id": 1},
        )

    before = snapshot(db)
    db.rollback()
    for i in [*range(10, 10 + len(invalid)), 99]:
        assert client.get(f"/api/products/{i}").status_code == 404
        assert order(1, i).status_code == 404
    assert order(10).status_code == 404
    assert client.get("/api/products/2").status_code == 200
    assert order(1, 2).status_code == 409
    assert snapshot(db) == before
    db.rollback()

    response = order(3, 1)
    assert response.status_code == 201
    assert response.json()["subtotal_npr"] == 50
    assert sorted(
        (i["product_id"], i["unit_price_npr"]) for i in response.json()["items"]
    ) == [(1, 20), (3, 30)]
    assert db.get(Product, 1).stock == db.get(Product, 3).stock == 2
    assert len(db.scalars(select(Order)).all()) == 1
    assert len(db.scalars(select(OrderItem)).all()) == 2


def test_postgres_order_rechecks_after_unpublish(postgres_workers):
    engine = postgres_workers
    with Session(engine) as db, db.begin():
        db.add_all([customer(), product(1)])
    with Session(engine) as db:
        db.add_all([address(), CartItem(user_id=1, product_id=1, quantity=1)])
        db.flush()
        rid = begin(db, 1)["reservation_id"]
    with (
        engine.connect() as connection,
        Session(connection, expire_on_commit=False) as buyer,
    ):
        # Keep a cached, eligible object to verify the locked read refreshes it.
        cached = buyer.get(Product, 1)
        buyer.commit()
        pid = connection.scalar(text("SELECT pg_backend_pid()"))
        connection.commit()

        def place():
            with pytest.raises(HTTPException) as exc:
                create_order(buyer, 1, OrderCreate(reservation_id=rid, address_id=1))
            return exc.value.status_code

        with ThreadPoolExecutor(max_workers=1) as pool:
            with engine.begin() as writer:
                writer.execute(text("UPDATE products SET is_active=false WHERE id=1"))
                assert cached.is_active
                pending = pool.submit(place)
                deadline = monotonic() + 3
                while not writer.scalar(
                    text("SELECT pg_backend_pid() = ANY(pg_blocking_pids(:pid))"),
                    {"pid": pid},
                ):
                    assert monotonic() < deadline, "order did not wait for product lock"
                    sleep(0.01)
            assert pending.result(timeout=6) == 409
    with Session(engine) as db:
        assert snapshot(db) == ([(1, 3)], [], [])
