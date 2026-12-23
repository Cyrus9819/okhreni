from concurrent.futures import ThreadPoolExecutor
from secrets import token_urlsafe
from threading import Barrier

from app.core.config import settings
from app.core.security import ALGORITHM, verify_password
from app.models import InventoryMovement, Order, OrderItem, Product, User
from app.schemas.auth import RegisterIn
from app.services import accounts, admin_access
from fastapi import HTTPException
from jose import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

BASE = "/api/customer"
PROFILE = BASE + "/profile"
ADDR = BASE + "/addresses"
REG = "/api/auth/register"
LOGIN = "/api/auth/login?audience=customer"
ADDRESS = dict(
    recipient="Test Person",
    phone="+9779812345678",
    province="Bagmati",
    district="Kathmandu",
    municipality="Kathmandu",
    ward=2,
    locality="Test locality",
)


def credentials(email="User@EXAMPLE.com"):
    return dict(email=email, password=token_urlsafe(20), full_name="Test Person")


def auth(response):
    assert response.status_code in (201, 200)
    assert "hashed_password" not in response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_accounts(client, db):
    data = credentials()
    for invalid in [
        dict(email="bad"),
        dict(full_name="   "),
        dict(password="short"),
        dict(password="ज" * 26),
    ]:
        response = client.post(REG, json=data | invalid)
        assert response.status_code == 422 and data["password"] not in response.text
    h = auth(client.post(REG, json=data))
    assert (
        client.post(REG, json=data | dict(email=data["email"].lower())).status_code
        == 409
    )
    with db.begin():
        user = db.scalar(select(User))
        assert user.email == "user@example.com" and verify_password(
            data["password"], user.hashed_password
        )
        expired = jwt.encode(
            dict(sub=str(user.id), exp=1, version=0),
            settings.secret_key,
            algorithm=ALGORITHM,
        )
    for path in [PROFILE, ADDR, "/api/orders/mine"]:
        assert client.get(path).status_code == 401
        assert (
            client.get(path, headers={"Authorization": "Bearer " + expired}).status_code
            == 401
        )
    assert client.get(PROFILE, headers=h).json()["full_name"] == "Test Person"
    assert (
        client.patch(
            PROFILE, headers=h, json=dict(full_name="Changed", user_id=3)
        ).status_code
        == 422
    )
    assert (
        client.patch(PROFILE, headers=h, json=dict(full_name="Changed")).json()[
            "full_name"
        ]
        == "Changed"
    )
    password = token_urlsafe(24)
    login = dict(email=data["email"], password=data["password"])
    assert client.post(LOGIN, json=login | dict(password=password)).status_code == 401
    other = auth(client.post(LOGIN, json=login))

    def change(old):
        return client.post(
            BASE + "/password",
            headers=h,
            json=dict(current_password=old, new_password=password),
        )

    assert change(password).status_code == 400
    assert change(data["password"]).status_code == 204
    for token in (h, other):
        assert client.get(PROFILE, headers=token).status_code == 401
    assert client.post(LOGIN, json=login).status_code == 401
    fresh = auth(client.post(LOGIN, json=login | dict(password=password)))
    assert client.post(BASE + "/logout", headers=fresh).status_code == 204
    assert client.get(PROFILE, headers=fresh).status_code == 401


def test_addresses_and_history(client, db):
    a = auth(client.post(REG, json=credentials()))
    b = auth(client.post(REG, json=credentials("second@example.com")))
    for change in [
        dict(ward=0),
        dict(ward=100),
        dict(ward=True),
        dict(phone="abcd"),
        dict(locality=" "),
        dict(user_id=2),
    ]:
        assert client.post(ADDR, headers=a, json=ADDRESS | change).status_code == 422
    assert client.post(ADDR, headers=a, json={}).status_code == 422

    def create():
        return client.post(ADDR, headers=a, json=ADDRESS).json()

    first, second = create(), create()
    assert first["is_default"] and not second["is_default"]
    url = f"{ADDR}/{second['id']}"
    for method, suffix in [("PUT", ""), ("PUT", "/default"), ("DELETE", "")]:
        assert (
            client.request(method, url + suffix, headers=b, json=ADDRESS).status_code
            == 404
        )
    assert client.get(ADDR, headers=b).json() == []
    assert client.put(url, headers=a, json=ADDRESS | dict(ward=5)).json()["ward"] == 5
    assert client.put(url + "/default", headers=a).json()["is_default"]
    assert [r["is_default"] for r in client.get(ADDR, headers=a).json()] == [
        True,
        False,
    ]
    assert client.delete(url, headers=a).status_code == 204
    assert client.get(ADDR, headers=a).json() == [first]
    uid = client.get(PROFILE, headers=a).json()["id"]
    with db.begin():
        db.add(
            Product(
                id=5,
                name="Test item",
                slug="test-item",
                price_npr=10,
                stock=4,
                description="Test",
            )
        )
    assert (
        client.post("/api/cart/items/5", headers=a, json={"quantity": 1}).status_code
        == 200
    )
    checkout = client.post("/api/cart/checkout", headers=a).json()
    placed = client.post(
        "/api/orders",
        headers=a,
        json=dict(reservation_id=checkout["reservation_id"], address_id=first["id"]),
    )
    assert placed.status_code == 201
    mine = client.get("/api/orders/mine?limit=1", headers=a).json()
    assert mine[0]["items"][0]["quantity"] == 1 and mine[0]["created_at"]
    assert "user_id" not in mine[0]
    assert client.get("/api/orders/mine?user_id=" + str(uid), headers=b).json() == []
    assert db.scalar(select(Order)).user_id == uid
    assert (
        db.scalar(select(InventoryMovement)).order_id
        == db.scalar(select(OrderItem)).order_id
    )


def test_admin_cannot_enter_customer_area(client, db):
    data = credentials()
    admin_access.provision(db, data["email"].lower(), data["password"])
    data.pop("full_name")
    h = auth(client.post("/api/auth/login", json=data))
    assert client.post(LOGIN, json=data).status_code == 401
    for path in [PROFILE, ADDR, "/api/orders/mine"]:
        assert client.get(path, headers=h).status_code == 403
    assert client.get("/api/admin/inventory", headers=h).status_code == 200


def test_postgres_duplicate_registration(postgres_workers):
    start = Barrier(2)

    def register(i):
        with Session(postgres_workers) as db:
            start.wait(timeout=5)
            try:
                accounts.register(db, RegisterIn(**credentials()), str(i))
                return 201
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(register, [1, 2])) == [201, 409]


def test_customer_revocation_survives_reactivation(client, db):
    from sqlalchemy import update

    data = credentials()
    h = auth(client.post(REG, json=data))
    for active in [False, True]:
        with db.begin():
            db.execute(update(User).values(is_active=active))
        assert client.get(PROFILE, headers=h).status_code == 401
    assert (
        client.get(
            PROFILE,
            headers=auth(
                client.post(LOGIN, json={k: data[k] for k in ("email", "password")})
            ),
        ).status_code
        == 200
    )


def test_postgres_first_address_race(postgres_workers):
    from app.api.deps import current_user
    from app.models import Address
    from app.schemas.auth import AddressIn
    from fastapi.security import HTTPAuthorizationCredentials
    from starlette.requests import Request

    with Session(postgres_workers) as db:
        result = accounts.register(db, RegisterIn(**credentials()), "peer")
        credentials_in = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials=result["access_token"]
        )
    start = Barrier(2)

    def add(ward):
        with Session(postgres_workers) as db:
            db.connection()
            start.wait(timeout=5)
            user = current_user(
                credentials_in,
                db,
                Request(
                    {"type": "http", "method": "POST", "path": ADDR, "headers": []}
                ),
            )
            accounts.save_address(db, user.id, AddressIn(**(ADDRESS | dict(ward=ward))))

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(add, [1, 2]))
    with Session(postgres_workers) as db:
        assert sorted(db.scalars(select(Address.is_default))) == [False, True]
