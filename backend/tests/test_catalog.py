"""Run the same catalogue contract against in-memory SQLite and isolated PostgreSQL."""

import os
import sqlite3
from secrets import token_urlsafe
from datetime import datetime, timezone
from unittest.mock import Mock
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError, IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.main import app
from app.models import Category, Product
from app.seed_categories import CategoryConflict, initialize_categories

EXPECTED = {
    "pull-up-equipment": "Pull-up Equipment",
    "parallettes": "Parallettes",
    "dip-equipment": "Dip Equipment",
    "resistance-training": "Resistance Training",
    "gymnastics-equipment": "Gymnastics Equipment",
    "accessories": "Accessories",
}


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


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "invalid",
        "sqlite://",
        "postgresql+psycopg://127.0.0.1:6000/dev",
        "postgresql+psycopg://remote:6000/okhreni_catalog_test",
        "postgresql+psycopg://127.0.0.1:5432/okhreni_catalog_test",
        TEST_ENDPOINT + "?host=remote",
    ],
    ids=[
        "missing",
        "malformed",
        "sqlite",
        "developer",
        "remote",
        "default-port",
        "override",
    ],
)
def test_reject_unsafe_configuration(raw):
    with pytest.raises(ValueError, match="TEST_DATABASE_URL"):
        checked_url(raw, "sqlite://")


def test_separate_application_database():
    assert checked_url(TEST_ENDPOINT, "sqlite://").port == 6000
    with pytest.raises(ValueError, match="TEST_DATABASE_URL"):
        checked_url(TEST_ENDPOINT, TEST_ENDPOINT)


# Psycopg resolves hostaddr separately from host. Service files can also
# supply parameters absent from the URL. Keep the CI service self-contained.
DRIVER_OVERRIDES = (
    "PGHOST",
    "PGHOSTADDR",
    "PGPORT",
    "PGSERVICE",
    "PGSERVICEFILE",
    "PGSYSCONFDIR",
    "PGDATABASE",
    "PGUSER",
    "PGOPTIONS",
)


def isolated_engine(env, application_url, factory=create_engine):
    endpoint = checked_url(env.get("TEST_DATABASE_URL"), application_url)
    conflicts = [key for key in DRIVER_OVERRIDES if env.get(key)]
    if conflicts:
        raise ValueError(
            "Unsafe PostgreSQL test configuration: remove " + ", ".join(conflicts)
        )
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
    return factory(
        url,
        connect_args={"hostaddr": "127.0.0.1", "connect_timeout": 5},
        hide_parameters=True,
    )


def synthetic_env():
    return {
        "TEST_DATABASE_URL": TEST_ENDPOINT,
        "TEST_DATABASE_USER": TEST_ROLE,
        "TEST_DATABASE_PASSWORD": token_urlsafe(24),
    }


@pytest.mark.parametrize("key", DRIVER_OVERRIDES)
def test_driver_override_rejected_before_engine_creation(key):
    factory = Mock()
    with pytest.raises(ValueError, match=key):
        isolated_engine({**synthetic_env(), key: "conflict"}, "sqlite://", factory)
    factory.assert_not_called()


@pytest.mark.parametrize(
    "key", ["TEST_DATABASE_URL", "TEST_DATABASE_USER", "TEST_DATABASE_PASSWORD"]
)
@pytest.mark.parametrize("missing", [True, False], ids=["absent", "empty"])
def test_required_configuration(key, missing):
    env = synthetic_env()
    if missing:
        del env[key]
    else:
        env[key] = ""
    factory = Mock()
    with pytest.raises(ValueError, match=key):
        isolated_engine(env, "sqlite://", factory)
    factory.assert_not_called()


def test_no_credentials_in_diagnostics(caplog, capsys):
    env = synthetic_env()
    password = env["TEST_DATABASE_PASSWORD"]
    wrong_user = token_urlsafe(16)
    embedded = make_url(TEST_ENDPOINT).set(username=wrong_user, password=password)
    unsafe = embedded.render_as_string(hide_password=False)
    factory = Mock()
    for key, value in [
        ("TEST_DATABASE_USER", wrong_user),
        ("TEST_DATABASE_URL", unsafe),
        ("TEST_DATABASE_URL", password),
        ("PGSERVICE", password),
    ]:
        with pytest.raises(ValueError) as failure:
            isolated_engine({**env, key: value}, "sqlite://", factory)
        assert password not in str(failure.value)
        assert wrong_user not in str(failure.value)
    factory.assert_not_called()
    output = capsys.readouterr()
    for secret in (wrong_user, password):
        assert secret not in output.out + output.err + caplog.text


def test_ci_connection_pins_network_address(caplog, capsys):
    env = synthetic_env()
    env["TEST_DATABASE_PASSWORD"] += "@/:%?# +"
    factory = Mock()
    isolated_engine(env, "sqlite://", factory)
    factory.assert_called_once()
    url = factory.call_args.args[0]
    assert url.username == TEST_ROLE
    assert url.password == env["TEST_DATABASE_PASSWORD"]
    assert make_url(url.render_as_string(hide_password=False)) == url
    assert factory.call_args.kwargs == {
        "connect_args": {"hostaddr": "127.0.0.1", "connect_timeout": 5},
        "hide_parameters": True,
    }
    output = capsys.readouterr()
    assert (
        env["TEST_DATABASE_PASSWORD"]
        not in str(url) + repr(url) + output.out + output.err + caplog.text
    )


@pytest.fixture(params=["memory", "postgres"])
def db(request):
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
                owner = prepare_schema(connection, schema)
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


MIGRATED_TABLES = {"categories", "products", "alembic_version"}


def transaction_identity(connection):
    return connection.exec_driver_sql("SELECT pg_backend_pid(), txid_current()").one()


def prepare_schema(connection, schema):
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
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    with TestClient(app) as http:
        yield http


def get_json(client, path, status=200):
    response = client.get(path)
    assert response.status_code == status, response.text
    return response.json()


def test_initialize_twice(db, client):
    assert get_json(client, "/api/categories") == []
    db.rollback()
    assert initialize_categories(db) == 6
    first = get_json(client, "/api/categories")
    assert {c["slug"]: c["name"] for c in first} == EXPECTED
    assert [c["name"] for c in first] == sorted(EXPECTED.values())
    assert all(set(c) == {"id", "name", "slug"} for c in first)
    db.rollback()
    assert initialize_categories(db) == 0
    assert get_json(client, "/api/categories") == first
    assert get_json(client, "/api/products") == []


@pytest.mark.parametrize(
    "name,slug",
    [
        ("Accessories", "different-slug"),
        ("Different name", "accessories"),
    ],
)
def test_conflict_is_atomic(db, name, slug):
    with db.begin():
        db.add(Category(name=name, slug=slug))
    with pytest.raises(CategoryConflict, match="Review the existing record") as error:
        initialize_categories(db)
    assert name in str(error.value) and slug in str(error.value)
    assert db.execute(select(Category.name, Category.slug)).all() == [(name, slug)]


def test_existing_associations_and_contract(db, client):
    with db.begin():
        legacy = Category(id=41, name="Training Equipment", slug="training-equipment")
        current = Category(id=97, name="Parallettes", slug="parallettes")
        db.add_all([legacy, current])
        db.flush()
        records = [
            ("alpha", current, 2),
            ("legacy", legacy, 1),
            ("beta", current, 4),
            ("uncategorised", None, 3),
            ("archived", current, 5),
        ]
        fixtures = {}
        for slug, category, day in records:
            item = Product(
                name=f"Fixture {slug}",
                slug=slug,
                category=category,
                price_npr=10,
                stock=0,
                is_active=slug != "archived",
                created_at=datetime(2025, 1, day, tzinfo=timezone.utc),
            )
            fixtures[slug] = item
            db.add(item)
        db.flush()
        ids = {slug: item.id for slug, item in fixtures.items()}
        before = db.execute(select(Product.__table__).order_by(Product.id)).all()

    assert initialize_categories(db) == 5
    assert db.execute(select(Product.__table__).order_by(Product.id)).all() == before
    rows = get_json(client, "/api/categories")
    assert {
        "id": 41,
        "name": "Training Equipment",
        "slug": "training-equipment",
    } in rows
    category_id = next(c["id"] for c in rows if c["slug"] == "parallettes")
    assert category_id == 97
    products = get_json(client, "/api/products")
    assert [p["slug"] for p in products] == ["beta", "uncategorised", "alpha", "legacy"]
    by_slug = {p["slug"]: p for p in products}
    assert by_slug["uncategorised"]["category_id"] is None
    assert by_slug["legacy"]["category_id"] == 41
    selected = [p for p in products if p["category_id"] == category_id]
    assert selected == [
        {
            "id": ids[slug],
            "category_id": category_id,
            "name": f"Fixture {slug}",
            "slug": slug,
            "description": "",
            "stock": 0,
            "price_npr": 10,
            "image_url": None,
            "is_active": True,
        }
        for slug in ("beta", "alpha")
    ]
    assert get_json(client, "/api/products?category=parallettes") == selected
    assert get_json(client, "/api/products?category=accessories") == []
    assert get_json(client, "/api/products?category=unknown") == []
    assert get_json(client, "/api/products?q=LpH") == [by_slug["alpha"]]
    assert get_json(client, "/api/products?q=fixture&category=parallettes") == selected
    for slug in by_slug:
        assert get_json(client, f"/api/products/{ids[slug]}") == by_slug[slug]
    for missing_id in (ids["archived"], max(ids.values()) + 1):
        assert get_json(client, f"/api/products/{missing_id}", 404) == {
            "detail": "Product not found"
        }


def test_foreign_key_is_enforced(db):
    with pytest.raises(IntegrityError) as failure:
        with db.begin():
            db.add(
                Product(name="Invalid", slug="invalid", price_npr=10, category_id=99999)
            )
    cause = failure.value.orig
    if db.get_bind().dialect.name == "postgresql":
        assert cause.sqlstate == "23503"
        assert cause.diag.table_name == "products"
        assert cause.diag.constraint_name == "products_category_id_fkey"
    else:
        assert cause.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_FOREIGNKEY
