from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.check_schema import check
from app.core.security import create_access_token
from app.models import AdminAccess, InventoryMovement, Product, User, CartItem, Order
from app.models.order import OrderEvent
from app.schemas.operations import Action, Operation
from app.schemas.order import OrderCreate
from app.services import operations as ops, orders, cart
from app.services.admin_access import fingerprint
from test_checkout import headers, setup

ADMIN = "/api/admin/orders"
MINE = "/api/orders"


def identities(db):
    setup(db)
    token = create_access_token("3", admin=True)
    with db.begin():
        db.add(
            User(
                id=3,
                email="op@example.com",
                full_name="Operator",
                role="admin",
                hashed_password="disabled",
            )
        )
        db.flush()
        grant = AdminAccess(user_id=3)
        db.add(grant)
        db.flush()
        grant.token_digest = fingerprint(token)
    return {"Authorization": "Bearer " + token}


@pytest.fixture
def sale(db, client):
    admin = identities(db)
    buyer = headers(1)
    assert (
        client.post(
            "/api/cart/items/1", headers=buyer, json={"quantity": 2}
        ).status_code
        == 200
    )
    rid = client.post("/api/cart/checkout", headers=buyer).json()["reservation_id"]
    data = dict(reservation_id=rid, address_id=1)
    for method in ("esewa", "khalti", "paid", ""):
        assert (
            client.post(
                MINE, headers=buyer, json=dict(data, payment_method=method)
            ).status_code
            == 422
        )
    with db.begin():
        check(db.connection())
        assert db.scalar(select(Order)) is None and db.get(Product, 1).stock == 3
    order = client.post(
        MINE, headers=buyer, json=dict(data, payment_method="cod")
    ).json()
    assert order["status"] == "placed" and order["payment_method"] == "cod"
    path = f"/{order['id']}"

    def detail():
        response = client.get(ADMIN + path, headers=admin)
        assert response.status_code == 200, response.text
        return response.json()

    def act(action, customer=False, code=200, **fields):
        body = (
            dict(
                version=detail()["version"], note="Checked with courier", action=action
            )
            | fields
        )
        res = client.post(
            (MINE if customer else ADMIN) + path + "/actions",
            headers=buyer if customer else admin,
            json=body,
        )
        assert res.status_code == code, res.text
        return res.json()

    return admin, detail, act


def dispatch(act):
    act("prepare", amount=40)
    act("dispatch", code=409, courier="Courier", reference="A")
    assert not act("early")["dispatched_at"]
    act("dispatch", code=409)
    assert act("dispatch", courier="Courier", reference="A")["dispatched_at"]


def test_cash_and_delivery(sale, client, db):
    admin, detail, act = sale
    dispatch(act)
    act("report", amount=100, reference="A")
    assert detail()["events"][-1]["details"]["difference_npr"] == -100
    assert client.get("/api/admin/summary", headers=admin).json()["unreconciled"] == 1
    assert (
        client.get(ADMIN + "?scope=attention", headers=admin).json()[0]["id"]
        == detail()["id"]
    )
    act("report", amount=100, reference="A", code=409)
    act("verify", amount=200, reference="A", code=409)
    act("payment_failed")
    act("report", amount=200, reference="B")
    act("verify", amount=199, reference="B", code=409)
    assert act("verify", amount=200, reference="B")["payment_status"] == "paid"
    act("verify", amount=200, reference="B", code=409)
    act("reconcile", amount=200, reference="deposit")
    assert act("receive", True)["status"] == "received"
    act("receive", True, version=0)
    assert len([e for e in detail()["events"] if e["action"] == "receive"]) == 1
    assert detail()["financials"]["reconciled"] == 200
    assert client.get(ADMIN, headers=admin).json() == []
    assert (
        len(
            client.get(
                ADMIN + "?scope=history&q=9812&status=received", headers=admin
            ).json()
        )
        == 1
    )
    stats = client.get("/api/admin/summary", headers=admin).json()
    assert stats["unreconciled"] == 0
    assert stats["verified"] == stats["received_today"] == 1 and stats["live"] == 0
    with db.begin():
        assert db.get(Product, 1).stock == 1
        assert db.scalars(select(InventoryMovement)).one().delta == -2
    act("request", True)
    assert act("approve")["request_status"] == "return_approved"
    assert act("return_complete")["status"] == "received"
    act("refund", amount=50, code=409)
    act(
        "inspect",
        inspection=[dict(product_id=1, quantity=3, restock=1, outcome="checked")],
        code=409,
    )
    items = [
        dict(product_id=1, quantity=2, restock=1, outcome="One damaged, one sealed")
    ]
    act("inspect", inspection=items)
    act("inspect", inspection=items, code=409)
    with db.begin():
        assert db.get(Product, 1).stock == 2
    act("refund", amount=201, code=409)
    act("refund", amount=50)
    history = detail()["events"]
    assert history[-1]["details"]["inspection_event"] == history[-2]["id"]
    assert history[-1]["related_id"] == next(
        e["id"] for e in history if e["action"] == "verify"
    )
    act("refund_sent", amount=49, reference="cash1", code=409)
    assert (
        act("refund_sent", amount=50, reference="cash1")["payment_status"]
        == "partially_refunded"
    )
    act("refund_reconcile", amount=50, reference="cash1")
    act("refund_reconcile", amount=50, reference="cash1", code=409)
    assert detail()["financials"]["refund_reconciled"] == 50
    act("refund", amount=150)
    act("refund_sent", amount=150, reference="cash1", code=409)
    assert (
        act("refund_sent", amount=150, reference="cash2")["payment_status"]
        == "refunded"
    )
    assert detail()["financials"]["refunded"] == 200
    act("refund", amount=1, code=409)


def test_admin_receipt_and_dispute(sale, client):
    admin, detail, act = sale
    dispatch(act)
    act("attempt")
    received = act("receive")
    assert received["payment_status"] == "unpaid"
    assert act("receive", version=1) == received
    act("dispute", True)
    assert detail()["disputed"] and detail()["received_at"] == received["received_at"]
    act("note", note="Private investigation")
    assert (
        "Private investigation"
        not in client.get(MINE + "/mine", headers=headers(1)).text
    )
    assert not act("resolve")["disputed"]
    assert detail()["status"] == "received"


def test_ownership_and_dispatch_boundary(sale, client, monkeypatch):
    admin, detail, act = sale
    path = "/" + str(detail()["id"])
    for h, code in (({}, 401), (headers(2), 403)):
        for url in (ADMIN + path, ADMIN, "/api/admin/customers", "/api/admin/summary"):
            assert client.get(url, headers=h).status_code == code
    for h, code in ((headers(2), 404), (admin, 403)):
        assert (
            client.post(
                MINE + path + "/actions",
                headers=h,
                json=dict(version=0, action="request", note="cancel"),
            ).status_code
            == code
        )
    assert client.patch(
        MINE + path + "/status?status=shipped", headers=admin
    ).status_code in (404, 405)
    assert (
        "hashed_password"
        not in client.get("/api/admin/customers?q=buyer", headers=admin).text
    )
    act("receive", True, code=409)
    act("verify", True, code=422)
    act("prepare", amount=0)
    from datetime import datetime

    deadline = ops.utc(datetime.fromisoformat(detail()["dispatch_eligible_at"]))
    monkeypatch.setattr(ops, "now", lambda: deadline - timedelta(microseconds=1))
    act("dispatch", courier="Test", reference="1", code=409)
    act("request", True)
    monkeypatch.setattr(ops, "now", lambda: deadline)
    act("dispatch", courier="Test", reference="1", code=409)
    act("reject")
    act("dispatch", courier="Test", reference="1")
    act("request", True)
    assert act("approve")["status"] == "dispatched"
    act("fail")
    assert act("return_complete")["status"] == "delivery_failed"


def test_cancel_atomic(sale, db, monkeypatch):
    admin, detail, act = sale
    act("prepare", amount=0)
    act("early")
    act("request", True)
    act("dispatch", courier="Test", reference="A", code=409)
    original = ops.restore

    def fail(*args):
        original(*args)
        raise HTTPException(409, "rollback")

    monkeypatch.setattr(ops, "restore", fail)
    act("approve", code=409)
    assert detail()["request_status"] == "pending"
    monkeypatch.setattr(ops, "restore", original)
    assert act("approve")["status"] == "cancelled"
    act("approve", code=409)
    with db.begin():
        assert db.get(Product, 1).stock == 3
        assert db.scalars(
            select(InventoryMovement.delta).order_by(InventoryMovement.id)
        ).all() == [-2, 2]


def test_postgres_simultaneous_approval(postgres_workers):
    with Session(postgres_workers) as db:
        identities(db)
        db.add(CartItem(user_id=1, product_id=1, quantity=2))
        db.flush()
        rid = cart.begin(db, 1)["reservation_id"]
        oid = orders.create_order(
            db, 1, OrderCreate(reservation_id=rid, address_id=1)
        ).id
        ops.apply(
            db, oid, db.get(User, 1), Action(action="request", note="cancel", version=0)
        )
    sync = Barrier(2)

    with Session(postgres_workers) as db:
        db.add(
            User(
                id=4,
                email="second@example.com",
                full_name="Second operator",
                role="admin",
                hashed_password="disabled",
            )
        )
        db.commit()

    def approve(uid):
        with Session(postgres_workers) as db:
            actor = db.get(User, uid)
            sync.wait(timeout=5)
            try:
                return ops.apply(
                    db,
                    oid,
                    actor,
                    Operation(action="approve", note="checked", version=1),
                ).status
            except HTTPException as exc:
                assert exc.status_code == 409
                return "conflict"

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(approve, [3, 4])) == ["cancelled", "conflict"]
    with Session(postgres_workers) as db:
        assert db.get(Product, 1).stock == 3
        assert len(db.scalars(select(OrderEvent)).all()) == 2
        assert len(db.scalars(select(InventoryMovement)).all()) == 2


def historical(connection):
    from alembic import command
    from test_hardening import config

    cfg = config()
    cfg.attributes["connection"] = connection
    command.upgrade(cfg, "0004_admin_revocation")
    with pytest.raises(SystemExit, match="revision mismatch"):
        check(connection)
    command.upgrade(cfg, "0007_cart_merge")
    connection.execute(
        text(
            "INSERT INTO users (id,email,full_name,hashed_password) VALUES (32,'old@example.com','Old','disabled')"
        )
    )
    connection.execute(
        text("""INSERT INTO orders (id,user_id,order_number,payment_method,subtotal_npr,total_npr,delivery_address,customer_phone)
        VALUES (1,32,'historical','undecided',50,50,'historical','unavailable')""")
    )

    if connection.dialect.name == "postgresql":
        for sql in (
            "INSERT INTO products (id,name,slug,price_npr,stock) VALUES (77,'Legacy','legacy',50,2)",
            "INSERT INTO order_items (order_id,product_id,product_name,unit_price_npr,quantity,line_total_npr) VALUES (1,77,'At sale',50,1,50)",
            "INSERT INTO inventory_movements (product_id,order_id,before_qty,delta,after_qty,kind,reason) VALUES (77,1,3,-1,2,'order','Legacy sale')",
            "INSERT INTO reservations (user_id,expires,state,order_id) VALUES (32,123,'converted',1)",
        ):
            connection.execute(text(sql))
        for revision in ("0008_operations", "0009_guest_checkout"):
            command.upgrade(cfg, revision)
            assert (
                connection.scalar(text("select version_num from alembic_version"))
                == revision
            )
            with pytest.raises(SystemExit):
                check(connection)


@pytest.mark.parametrize("before_upgrade", [historical], indirect=True)
def test_historical_order(db):
    check(db.connection())
    order = db.get(Order, 1)
    assert (
        order.total_npr == 50
        and order.version == 0
        and order.payment_method == "undecided"
    )
    assert not order.disputed and not ops.ledger(db, order)
    if db.get_bind().dialect.name == "postgresql":
        from sqlalchemy import inspect

        schema = inspect(db.connection())
        assert "uq_guest_digest" in {
            i["name"] for i in schema.get_indexes("reservations")
        }
        assert "ck_orders_owner" in {
            c["name"] for c in schema.get_check_constraints("orders")
        }
        assert "users" in {
            k["referred_table"] for k in schema.get_foreign_keys("orders")
        }
        assert order.user_id == 32 and db.get(User, 32).full_name == "Old"
        assert (
            order.items[0].product_name == "At sale"
            and order.items[0].unit_price_npr == 50
        )
        assert db.get(Product, 77).stock == 2
        assert db.scalar(select(InventoryMovement)).delta == -1
        assert (
            db.scalar(text("select order_id from reservations where user_id=32")) == 1
        )


def test_event_constraints(sale, db):
    from sqlalchemy.exc import IntegrityError

    _, detail, act = sale
    act("note")
    event = detail()["events"][0]
    with db.begin():
        for version, amount in [(1, 0), (2, -1)]:
            with pytest.raises(IntegrityError), db.begin_nested():
                db.add(
                    OrderEvent(
                        order_id=1,
                        actor_id=3,
                        version=version,
                        action="note",
                        amount=amount,
                        details={},
                        created_at=ops.now(),
                        payment_status="unpaid",
                        status="placed",
                    )
                )
                db.flush()
        assert db.get(OrderEvent, event["id"]).version == 1


@pytest.mark.parametrize(
    "race", ["dispatch", "verify", "receive", "inspect", "refund_sent"]
)
def test_postgres_conflicting_operations(postgres_workers, race):
    with Session(postgres_workers) as db:
        identities(db)
        db.add(CartItem(user_id=1, product_id=1, quantity=1))
        db.flush()
        rid = cart.begin(db, 1)["reservation_id"]
        oid = orders.create_order(
            db, 1, OrderCreate(reservation_id=rid, address_id=1)
        ).id

        def command(action, version, **kw):
            return Operation(action=action, version=version, note="checked", **kw)

        def run(data):
            ops.apply(db, oid, db.get(User, 3), data)

        run(command("prepare", 0, amount=10))
        run(command("early", 1))
        dispatch_cmd = command("dispatch", 2, courier="Courier", reference="parcel")
        if race == "dispatch":
            actions = [
                (3, dispatch_cmd),
                (1, Action(action="request", version=2, note="cancel")),
            ]
        else:
            run(dispatch_cmd)
            run(command("report", 3, amount=90, reference="courier"))
            verify = command("verify", 4, amount=90, reference="verified")
            if race == "verify":
                actions = [(3, verify)] * 2
            elif race == "receive":
                actions = [
                    (1, Action(action="receive", version=4)),
                    (3, command("receive", 4)),
                ]
            else:
                run(verify)
                run(command("receive", 5))
                ops.apply(
                    db,
                    oid,
                    db.get(User, 1),
                    Action(action="request", version=6, note="return"),
                )
                run(command("approve", 7))
                run(command("return_complete", 8))
                inspection = command(
                    "inspect",
                    9,
                    inspection=[
                        dict(product_id=1, quantity=1, restock=1, outcome="sealed")
                    ],
                )
                if race == "inspect":
                    actions = [(3, inspection)] * 2
                else:
                    run(inspection)
                    run(command("refund", 10, amount=30))
                    actions = [
                        (3, command("refund_sent", 11, amount=30, reference="refund"))
                    ] * 2
    sync = Barrier(2)

    def execute(pair):
        with Session(postgres_workers) as db:
            actor = db.get(User, pair[0])
            sync.wait(timeout=5)
            try:
                ops.apply(db, oid, actor, pair[1])
                return True
            except HTTPException as exc:
                assert exc.status_code == 409
                return False

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(execute, actions)) == (2 if race == "receive" else 1)
    with Session(postgres_workers) as db:
        order = db.get(Order, oid)
        if race == "dispatch":
            assert (order.status, order.request_status) in {
                ("preparing", "pending"),
                ("dispatched", None),
            }
            assert order.version == 3
        elif race in ("inspect", "refund_sent", "receive"):
            events = ops.ledger(db, order)
            assert len([e for e in events if e.action == race]) == 1
            if race == "receive":
                assert order.payment_status == "unpaid" and order.status == "received"
            else:
                assert db.get(Product, 1).stock == 3
                assert len(db.scalars(select(InventoryMovement)).all()) == 2
                assert ops.financials(order, events)["refunded"] == (
                    30 if race == "refund_sent" else 0
                )
                return
        else:
            assert order.payment_status == "paid" and order.version == 5
            assert len([e for e in ops.ledger(db, order) if e.action == "verify"]) == 1
        assert db.get(Product, 1).stock == 2


def test_inventory_pages_and_movement(sale, db, client):
    admin, detail, _ = sale
    base = "/api/admin/inventory"
    with db.begin():
        db.add_all(
            Product(id=i, name=f"Other {i}", slug=f"other-{i}", price_npr=20, stock=5)
            for i in range(2, 19)
        )

    def rows(params):
        return client.get(base + params, headers=admin).json()

    page = rows("?limit=16")
    assert len(page) == 16 and page[0]["stock"] == 1 and page[0]["available"] == 1
    assert [p["id"] for p in rows("?limit=16&offset=15")] == [16, 17, 18]
    assert len(rows("?status=low&q=Fixture")) == 1
    assert rows("/movements?kind=order")[0]["order_id"] == detail()["id"]
