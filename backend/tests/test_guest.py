from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import pytest
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.api.guest import Delivery, confirm
from app.models import Order, User, InventoryMovement, Product, Reservation
from app.services import availability
from test_operations import identities, headers, ADMIN
from test_accounts import ADDRESS

base = "/api/guest/"
delivery = dict(address=ADDRESS, email="buyer1@example.com", payment_method="cod")
body = dict(delivery, items=[dict(product_id=1, quantity=1)])


def auth(code):
    return {"Authorization": "Bearer " + code}


def test_guest(client, db):
    admin = identities(db)
    for invalid in [
        dict(address={}),
        dict(address=ADDRESS | dict(phone="bad")),
        dict(payment_method="esewa"),
        dict(total_npr=1),
    ]:
        assert client.post(base + "review", json=body | invalid).status_code == 422
    for _ in range(2):
        review = client.post(base + "review", json=body)
        assert review.status_code == 200, review.text
        assert review.json()["total_npr"] == 80
        h = auth(review.json()["code"])
        assert client.get(base + "receipt", headers=h).status_code == 404
        assert (
            client.post(
                base + "confirm", headers=h, json=delivery | dict(email=None)
            ).status_code
            == 409
        )
        res = client.post(base + "confirm", headers=h, json=delivery)
        assert res.status_code == 200 and res.headers["cache-control"] == "no-store"
        assert (
            client.post(base + "confirm", headers=h, json=delivery).json() == res.json()
        )
        assert client.get(base + "receipt", headers=h).json() == res.json()
        assert (
            "address" not in res.text
            and "phone" not in res.text
            and "email" not in res.text
        )
        if _ == 0:
            first = h
            ref = res.json()["order_number"]
    assert res.json()["order_number"] != ref
    assert (
        client.get(
            base + "receipt",
            headers=first,
            params={"order_number": res.json()["order_number"]},
        ).json()["order_number"]
        == ref
    )
    assert client.get(base + "receipt", headers=auth(ref)).status_code == 404
    assert client.get("/api/orders/mine", headers=headers(1)).json() == []
    assert (
        client.post(
            "/api/orders/1/actions",
            headers=headers(1),
            json=dict(action="request", note="cancel", version=0),
        ).status_code
        == 404
    )
    assert len(client.get(ADMIN + "?q=Test%20Person", headers=admin).json()) == 2
    assert client.get(ADMIN + "/1", headers=admin).json()["customer"] is None
    assert (
        client.post(
            ADMIN + "/1/actions",
            headers=admin,
            json=dict(action="prepare", amount=20, note="confirmed", version=0),
        ).status_code
        == 200
    )
    assert client.get(base + "receipt", headers=first).json()["total_npr"] == 100
    assert db.scalar(select(func.count()).select_from(User)) == 3
    assert db.get(Product, 1).stock == 1
    assert db.scalar(select(func.count()).select_from(InventoryMovement)) == 2
    assert db.get(Order, 1).user_id is None


@pytest.mark.parametrize("failure", ["expired", "hidden", "stock", "price", "release"])
def test_invalid_guest(client, db, monkeypatch, failure):
    identities(db)
    assert (
        client.post(
            base + "review", json=body | dict(items=[dict(product_id=1, quantity=4)])
        ).status_code
        == 409
    )
    review = client.post(base + "review", json=body | dict(email=None)).json()
    assert client.get("/api/products/1").json()["stock"] == 2
    h = auth(review["code"])
    if failure == "expired":
        monkeypatch.setattr(availability, "now", lambda: review["expires"])
    elif failure == "release":
        assert client.delete(base + "review", headers=h).status_code == 204
    else:
        with db.begin():
            p = db.get(Product, 1)
            if failure == "stock":
                p.stock = 0
            if failure == "hidden":
                p.is_active = False
            if failure == "price":
                p.price_npr = 2
    assert (
        client.post(
            base + "confirm", headers=h, json=delivery | dict(email=None)
        ).status_code
        == 409
    )
    assert (
        db.scalar(select(Order)) is None
        and db.scalar(select(InventoryMovement)) is None
    )


def test_postgres_guest_replay(postgres_workers):
    from app.api.guest import Review, review
    from starlette.requests import Request

    with Session(postgres_workers) as db:
        identities(db)
        code = review(Review(**body), Request({"type": "http"}), db)["code"]
    barrier = Barrier(2)

    def buy(_):
        with Session(postgres_workers) as db:
            db.connection()
            barrier.wait(timeout=5)
            return confirm(
                Delivery(**delivery),
                HTTPAuthorizationCredentials(scheme="Bearer", credentials=code),
                db,
            ).id

    with ThreadPoolExecutor(2) as pool:
        assert len(set(pool.map(buy, [0, 1]))) == 1
    with Session(postgres_workers) as db:
        assert db.scalars(select(InventoryMovement)).one().delta == -1
        assert db.scalars(select(Reservation)).one().state == "converted"


def test_guest_actions(client, db, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "dispatch_hold_hours", 0)
    admin = identities(db)
    h = auth(client.post(base + "review", json=body).json()["code"])
    placed = client.post(base + "confirm", headers=h, json=delivery).json()
    assert placed["version"] == 0
    request = dict(action="request", version=0, note="Please cancel")
    for bad in [auth(placed["order_number"]), headers(1), {}]:
        assert (
            client.post(base + "actions", headers=bad, json=request).status_code == 404
        )
    assert client.post(base + "actions", headers=h, json=request).status_code == 200
    assert client.post(base + "actions", headers=h, json=request).status_code == 409
    assert (
        client.post(
            base + "actions", headers=h, json=dict(action="approve", version=1)
        ).status_code
        == 422
    )

    def act(action, v, code=200, **kw):
        res = client.post(
            ADMIN + "/1/actions",
            headers=admin,
            json=dict(action=action, version=v, note="checked", **kw),
        )
        assert res.status_code == code

    act("reject", 1)
    act("prepare", 2, amount=0)
    act("dispatch", 3, reference="test", courier="carrier")
    for v, action in [(4, "receive"), (4, "receive"), (5, "dispute"), (6, "request")]:
        res = client.post(
            base + "actions",
            headers=h,
            json=dict(action=action, version=v, note="please review"),
        )
        assert res.status_code == 200
        assert set(res.json()) == set(placed)
    act("approve", 7)
    detail = client.get(ADMIN + "/1", headers=admin).json()
    assert detail["request_status"] == "return_approved" and detail["disputed"]
    assert detail["events"][0]["actor_id"] is None
    assert detail["events"][0]["details"]["actor"] == "guest"
    assert (
        len(client.get(ADMIN + "?scope=all&payment_status=paid", headers=admin).json())
        == 0
    )
    assert (
        len(
            client.get(ADMIN + "?scope=all&payment_status=unpaid", headers=admin).json()
        )
        == 1
    )


def test_verified_guest_request(client, db):
    admin = identities(db)
    h = auth(client.post(base + "review", json=body).json()["code"])
    client.post(base + "confirm", headers=h, json=delivery)
    url = ADMIN + "/1/actions"
    data = dict(action="guest_request", version=0, note="Guest requests cancellation")
    assert client.post(url, headers=admin, json=data).status_code == 409
    data["verification_method"] = "Verified callback"
    assert client.post(url, headers=admin, json=data).status_code == 200
    action = dict(action="approve", version=1, note="Authorised")
    assert client.post(url, headers=admin, json=action).status_code == 200
    assert client.post(url, headers=admin, json=action).status_code == 409
    assert db.get(Product, 1).stock == 3
    event = client.get(ADMIN + "/1", headers=admin).json()["events"][0]
    assert (
        event["actor_id"] == 3
        and event["details"]["verification_method"] == "Verified callback"
    )
