"""Independent transactions. Every case requires the guarded disposable service."""

from concurrent.futures import ThreadPoolExecutor
from secrets import token_urlsafe
from threading import Barrier

import pytest
from app.api.deps import current_user
from app.models import AdminAccess, CatalogueEvent, Category, LoginBucket, Product, User
from app.schemas.product import ProductCreate, ProductPatch
from app.services import admin_access as auth
from app.services import catalog
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

EMAIL = "fixture@example.com"


def race(engine, operations):
    barrier = Barrier(len(operations), timeout=10)

    def worker(operation):
        with engine.connect() as conn, Session(conn) as db:
            pid = conn.scalar(text("SELECT pg_backend_pid()"))
            conn.commit()
            barrier.wait()
            try:
                operation(db)
                return pid, 200
            except HTTPException as exc:
                return pid, exc.status_code

    with ThreadPoolExecutor(max_workers=len(operations)) as pool:
        results = list(pool.map(worker, operations))
    assert len(set(pid for pid, _ in results)) == len(results)
    return sorted(status for _, status in results)


def test_postgres_catalogue_races(postgres_workers):
    engine = postgres_workers
    with Session(engine) as db, db.begin():
        db.add(Category(id=1, name="Accessories", slug="accessories"))
        db.add_all(
            [
                User(
                    id=i,
                    email=f"{i}@example.com",
                    full_name="Fixture",
                    role="admin",
                    hashed_password="disabled",
                )
                for i in (1, 2)
            ]
        )
    data = ProductCreate(
        name="Example",
        slug="example",
        price_npr=10,
        category_id=1,
        description="Fixture",
    )
    assert race(engine, [lambda db: catalog.create_product(db, 1, data)] * 2) == [
        200,
        409,
    ]
    with Session(engine) as db:
        pid = db.scalar(select(Product.id))

    def edit(actor):
        return lambda db: catalog.update_product(
            db, actor, pid, 1, ProductPatch(name=f"Edit {actor}")
        )

    assert race(engine, [edit(1), edit(2)]) == [200, 409]
    assert race(
        engine,
        [
            lambda db: catalog.transition(db, 1, pid, 2, "publish"),
            lambda db: catalog.transition(db, 2, pid, 2, "archive"),
        ],
    ) == [200, 409]
    with Session(engine) as db:
        row = db.get(Product, pid)
        events = db.scalars(select(CatalogueEvent).order_by(CatalogueEvent.id)).all()
        assert len(events) == 3 and row.revision == 3
        assert row.name == f"Edit {events[1].actor_id}"
        assert events[2].action == ("archive" if row.archived_at else "publish")
        assert row.is_active == (row.archived_at is None)


def test_postgres_concurrent_budget(postgres_workers, monkeypatch):
    monkeypatch.setattr(auth, "login_window", lambda: 42)

    def attempt(db):
        auth.throttle(db, "peer", EMAIL)

    assert race(postgres_workers, [attempt] * 10) == [200] * 8 + [429] * 2
    with Session(postgres_workers) as db:
        assert db.get(LoginBucket, auth.bucket_key("ip:peer")).attempts == 10
        assert db.get(LoginBucket, auth.bucket_key("email:" + EMAIL)).attempts == 8


@pytest.mark.parametrize("change", ["password", "grant", "disable", "role"])
def test_postgres_login_revalidation(postgres_workers, monkeypatch, change):
    engine = postgres_workers
    password = token_urlsafe(25)
    with Session(engine) as db:
        auth.provision(db, EMAIL, password)
    barrier = Barrier(2, timeout=10)
    verify = auth.verify_password

    def pause(*args):
        assert engine.pool.checkedout() == 0
        result = verify(*args)
        barrier.wait()
        barrier.wait()
        return result

    monkeypatch.setattr(auth, "verify_password", pause)

    def login():
        with Session(engine) as db:
            with pytest.raises(HTTPException) as exc:
                auth.login(db, "peer", EMAIL, password)
            assert exc.value.status_code == 401

    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(login)
        barrier.wait()
        with Session(engine) as writer:
            if change == "password":
                auth.provision(writer, EMAIL, token_urlsafe(25), rotate=True)
            elif change == "grant":
                writer.execute(delete(AdminAccess))
            elif change == "disable":
                writer.scalar(select(User)).is_active = False
            else:
                writer.scalar(select(User)).role = "customer"
            writer.commit()
        barrier.wait()
        result.result(timeout=10)
    with Session(engine) as db:
        assert db.scalar(select(AdminAccess.token_digest)) is None


def test_postgres_revocation(postgres_workers):
    password = token_urlsafe(25)
    with Session(postgres_workers) as db:
        auth.provision(db, EMAIL, password)
        token = auth.login(db, "peer", EMAIL, password)["access_token"]
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    with (
        postgres_workers.connect() as a,
        postgres_workers.connect() as b,
        Session(a) as first,
        Session(b) as second,
    ):
        assert a.connection.driver_connection is not b.connection.driver_connection
        actor = current_user(credentials, first)
        auth.logout(first, actor, token)
        with pytest.raises(HTTPException) as exc:
            current_user(credentials, second)
        assert exc.value.status_code == 401


@pytest.mark.parametrize("kind", ["disable", "demote", "remove"])
def test_postgres_restore_requires_login(postgres_workers, kind):
    from sqlalchemy import update

    engine = postgres_workers
    password = token_urlsafe(25)
    with (
        engine.connect() as a,
        engine.connect() as b,
        Session(a) as writer,
        Session(b) as reader,
    ):
        assert a.connection.driver_connection is not b.connection.driver_connection
        auth.provision(writer, EMAIL, password)
        token = auth.login(reader, "peer", EMAIL, password)["access_token"]
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        actor = current_user(credentials, reader)
        uid = actor.id
        reader.commit()
        for restore in [False, True]:
            with writer.begin():
                if kind == "remove":
                    if restore:
                        writer.add(AdminAccess(user_id=uid))
                    else:
                        writer.execute(delete(AdminAccess))
                elif kind == "disable":
                    writer.execute(update(User).values(is_active=restore))
                else:
                    writer.execute(
                        update(User).values(role="admin" if restore else "customer")
                    )
            with pytest.raises(HTTPException) as exc:
                current_user(credentials, reader)
            assert exc.value.status_code == 401
            reader.rollback()
        fresh = auth.login(writer, "peer", EMAIL, password)["access_token"]
        assert (
            current_user(
                HTTPAuthorizationCredentials(scheme="Bearer", credentials=fresh), reader
            ).id
            == uid
        )
        with pytest.raises(HTTPException):
            current_user(credentials, reader)
