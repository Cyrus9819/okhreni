"""Run the same catalogue contract against in-memory SQLite and isolated PostgreSQL."""

import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from app.core.config import settings
from app.db.loopback import DRIVER_OVERRIDES as DRIVER_OVERRIDES
from app.db.loopback import loopback_engine
from app.db.session import get_db
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session

TEST_ROLE = "okhreni_test"
TEST_DB = "okhreni_catalog_test"
TEST_ENDPOINT = "postgresql+psycopg://127.0.0.1:6000/okhreni_catalog_test"


def checked_url(raw, application_url):
    try:
        url = make_url(raw or "")
        normal = make_url(application_url)
        if (
            url.drivername == "postgresql+psycopg"
            and url.host == "127.0.0.1"
            and url.port is not None
            and 0 < url.port <= 65535
            and url.port != 5432
            and url.username is None
            and url.password is None
            and url.database == TEST_DB
            and not url.query
            and normal.database != url.database
        ):
            return url
    except (ArgumentError, ValueError):
        pass
    raise ValueError(
        "Missing or unsafe TEST_DATABASE_URL. Use a dedicated disposable PostgreSQL "
        "service as described in docs/ARCHITECTURE.md."
    )


def isolated_engine(env, application_url, factory=create_engine):
    endpoint = checked_url(env.get("TEST_DATABASE_URL"), application_url)
    user = env.get("TEST_DATABASE_USER")
    password = env.get("TEST_DATABASE_PASSWORD")
    if user != TEST_ROLE or not password or not password.strip() or "\x00" in password:
        raise ValueError(
            "Missing or unsafe TEST_DATABASE_USER or TEST_DATABASE_PASSWORD"
        )
    # Keep credentials separate from URL syntax, including reserved characters.
    url = URL.create(
        endpoint.drivername,
        username=user,
        password=password,
        host=endpoint.host,
        port=endpoint.port,
        database=endpoint.database,
    )
    return loopback_engine(url, env, factory)


@pytest.fixture(params=["memory", "postgres"])
def db(request, before_upgrade):
    postgres = request.param == "postgres"
    if postgres:
        try:
            engine = isolated_engine(os.environ, settings.database_url)
        except ValueError as error:
            pytest.fail(str(error), pytrace=False)
    else:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False})

    try:
        with engine.connect() as connection:
            schema = "catalog_" + uuid4().hex if postgres else None
            owner = None
            transaction = connection.begin()
            try:
                owner = prepare_schema(connection, schema, before_upgrade)
                assert (
                    transaction.is_active
                    and connection.get_transaction() is transaction
                )
                with Session(
                    connection, join_transaction_mode="create_savepoint"
                ) as session:
                    yield session
                assert (
                    transaction.is_active
                    and connection.get_transaction() is transaction
                )
                if schema:
                    assert transaction_identity(connection) == owner
                    assert connection.scalar(text("SELECT current_schema()")) == schema
            finally:
                transaction.rollback()
                if owner is not None:
                    # A new transaction must see neither the schema nor its relations.
                    assert connection.scalar(
                        text("SELECT to_regnamespace(:name) IS NULL"), {"name": schema}
                    )
                    for table in MIGRATED_TABLES:
                        assert connection.scalar(
                            text("SELECT to_regclass(:table) IS NULL"),
                            {"table": f"{schema}.{table}"},
                        )
                    connection.rollback()
    finally:
        engine.dispose()


MIGRATED_TABLES = {
    "categories",
    "products",
    "alembic_version",
    "admin_access",
    "login_buckets",
    "catalogue_events",
    "customer_addresses",
    "inventory_movements",
    "reservations",
    "held_items",
    "cart_items",
    "cart_merges",
    "order_events",
}


def transaction_identity(connection):
    return connection.exec_driver_sql("SELECT pg_backend_pid(), txid_current()").one()


@pytest.fixture
def before_upgrade(request):
    """Optionally populate the historical schema before applying newer revisions."""
    return getattr(request, "param", None)


def prepare_schema(connection, schema, before_upgrade):
    if schema:
        identity = connection.exec_driver_sql(
            "SELECT current_database(), current_user"
        ).one()
        if tuple(identity) != (TEST_DB, TEST_ROLE):
            pytest.fail("Unexpected PostgreSQL test database or role")
        connection.exec_driver_sql(f"CREATE SCHEMA {schema}")
        connection.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
        assert connection.scalar(text("SELECT current_schema()")) == schema
        # Only this backend transaction can see the newly created schema.
        owner = transaction_identity(connection)
    else:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        connection.exec_driver_sql("BEGIN")

    config = Config()
    directory = Path(__file__).resolve().parents[1] / "alembic"
    config.set_main_option("script_location", str(directory))
    config.attributes["connection"] = connection
    if before_upgrade:
        command.upgrade(config, "0001_initial")
        before_upgrade(connection)
    command.upgrade(config, "head")
    if schema:
        assert transaction_identity(connection) == owner
        assert connection.scalar(text("SELECT current_schema()")) == schema
        tables = connection.scalars(
            text("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = :name"),
            {"name": schema},
        )
        assert MIGRATED_TABLES <= set(tables)
        assert connection.scalar(text("SELECT version_num FROM alembic_version"))
        return owner


@pytest.fixture
def client(db, monkeypatch):
    def request_session():
        # Match production request lifetimes while keeping all writes under
        # the same test connection's outer transaction.
        with Session(
            db.get_bind(), autoflush=False, join_transaction_mode="create_savepoint"
        ) as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_db, request_session)
    with TestClient(app) as http:
        yield http


@pytest.fixture
def postgres_workers():
    """Only on the guarded disposable service. Commit a unique worker schema."""
    engine = isolated_engine(os.environ, settings.database_url)
    schema = "workers_" + uuid4().hex
    created = False
    try:
        with engine.begin() as conn:
            # Same identity and migration checks as the rollback fixture.
            prepare_schema(conn, schema, None)
            oid = conn.scalar(text("select current_schema()::regnamespace::oid"))
        created = True

        def scope(conn):
            conn.exec_driver_sql("SET LOCAL lock_timeout='5s'")
            conn.exec_driver_sql("SET LOCAL statement_timeout='10s'")
            conn.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
            identity = conn.exec_driver_sql(
                "SELECT current_database(),current_user,current_schema()::regnamespace::oid"
            ).one()
            if tuple(identity) != (TEST_DB, TEST_ROLE, oid):
                raise RuntimeError("Unexpected worker database, role or schema")

        event.listen(engine, "begin", scope)
        try:
            yield engine
        finally:
            event.remove(engine, "begin", scope)
    finally:
        try:
            if created:
                with engine.begin() as conn:
                    identity = conn.execute(
                        text(
                            "SELECT current_database(),current_user,to_regnamespace(:name)::oid"
                        ),
                        {"name": schema},
                    ).one()
                    if tuple(identity) != (TEST_DB, TEST_ROLE, oid):
                        raise RuntimeError("Refusing cleanup outside worker schema")
                    conn.exec_driver_sql("SET LOCAL lock_timeout='5s'")
                    conn.exec_driver_sql(f"DROP SCHEMA {schema} CASCADE")
                with engine.connect() as conn:
                    assert conn.scalar(
                        text("SELECT to_regnamespace(:name) IS NULL"), {"name": schema}
                    )
        finally:
            engine.dispose()
