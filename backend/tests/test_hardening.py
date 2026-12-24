import io
from pathlib import Path
from secrets import token_hex, token_urlsafe
from unittest.mock import MagicMock

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from app import seed
from app.core import security
from app.core.config import Settings, settings
from app.models import LoginBucket, Product
from app.services import admin_access as auth
from pydantic import ValidationError


def config():
    cfg = Config(output_buffer=io.StringIO())
    cfg.set_main_option(
        "script_location", str(Path(__file__).resolve().parents[1] / "alembic")
    )
    return cfg


def test_ordinary_migration_path(monkeypatch, caplog, capsys):
    password = token_urlsafe(25) + "@/%:?# +"
    url = sa.URL.create(
        "postgresql+psycopg",
        username="synthetic",
        password=password,
        host="127.0.0.1",
        database="unused",
    )
    raw = url.render_as_string(hide_password=False)
    monkeypatch.setattr(settings, "database_url", raw)
    cfg = config()
    assert ScriptDirectory.from_config(cfg).get_heads() == ["0010_guest_events"]
    command.upgrade(cfg, "head", sql=True)
    sql = cfg.output_buffer.getvalue()
    for table in ("orders", "reservations"):
        statement = f"ALTER TABLE {table} ALTER COLUMN user_id DROP NOT NULL;"
        assert sql.count(statement) == 1
        sql = sql.replace(statement, "")
    guest_actor = "ALTER TABLE order_events ALTER COLUMN actor_id DROP NOT NULL;"
    assert sql.count(guest_actor) == 1 and "ck_guest_event" in sql
    assert "ADD COLUMN revision" in sql and "DROP " not in sql.replace(guest_actor, "")
    memory = sa.create_engine("sqlite://")
    seen = []

    def factory(parsed, **kwargs):
        seen.append(parsed == url and kwargs["hide_parameters"])
        return memory

    monkeypatch.setattr(sa, "create_engine", factory)
    command.upgrade(cfg, "head")
    assert seen == [True]
    assert "revision" in {c["name"] for c in sa.inspect(memory).get_columns("products")}
    memory.dispose()

    def fail(*args, **kwargs):
        raise RuntimeError(raw)

    monkeypatch.setattr(sa, "create_engine", fail)
    with pytest.raises(RuntimeError, match="connection failed") as err:
        command.upgrade(config(), "head")
    captured = capsys.readouterr()
    assert (
        password.split("@")[0]
        not in str(err.value) + captured.out + captured.err + caplog.text + sql
    )


def test_environment(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
    for invalid in (
        "production-unknown",
        "",
        "x" * 64,
        "replace-" + token_hex(32),
        "1234567890abcdef" * 4,
    ):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, app_env="production", secret_key=invalid)
    for mode in ("development", "test"):
        assert (
            Settings(_env_file=None, app_env=mode).secret_key
            != Settings(_env_file=None, app_env=mode).secret_key
        )
    key = token_hex(32)

    def worker():
        instance = Settings(_env_file=None, app_env="production", secret_key=key)
        monkeypatch.setattr(security, "settings", instance)
        monkeypatch.setattr(auth, "settings", instance)

    worker()
    token = security.create_access_token("5", admin=True)
    bucket = auth.bucket_key("ip:peer")
    worker()
    assert security.decode_token(token) == "5" and auth.bucket_key("ip:peer") == bucket


def test_seed_guard(monkeypatch):
    from app.db.loopback import DRIVER_OVERRIDES

    for name in DRIVER_OVERRIDES:
        monkeypatch.delenv(name, raising=False)
    session = MagicMock()
    monkeypatch.setattr(seed, "Session", session)
    factory = MagicMock()
    real = seed.loopback_engine
    monkeypatch.setattr(
        seed, "loopback_engine", lambda url, env: real(url, env, factory)
    )
    url = sa.URL.create(
        "postgresql+psycopg",
        host="127.0.0.1",
        port=6201,
        username="okhreni_demo",
        database="okhreni_demo",
        password=token_urlsafe(22) + "@/%",
    )

    def configure(target):
        monkeypatch.setattr(
            settings, "database_url", target.render_as_string(hide_password=False)
        )

    configure(url)
    for mode, opt in [("production", True), ("test", True), ("development", False)]:
        monkeypatch.setattr(settings, "app_env", mode)
        with pytest.raises(SystemExit):
            seed.run(confirm_demo=opt)
    for wrong in [
        url.set(database="ordinary"),
        url.set(username="ordinary"),
        url.set(host="example.invalid"),
        url.set(query={"host": "other"}),
        url.set(drivername="postgresql"),
        url.set(password=" "),
    ]:
        configure(wrong)
        with pytest.raises(SystemExit):
            seed.run(confirm_demo=True)
    configure(url)
    for name in DRIVER_OVERRIDES:
        monkeypatch.setenv(name, "unexpected")
        with pytest.raises(SystemExit):
            seed.run(confirm_demo=True)
        monkeypatch.delenv(name)
    factory.assert_not_called()
    session.assert_not_called()
    db = session.return_value.__enter__.return_value
    insert = MagicMock()
    monkeypatch.setattr(seed, "_insert_demo", insert)
    identity = ("okhreni_demo", "okhreni_demo", "127.0.0.1", "127.0.0.1", 6201)
    for index in range(len(identity)):
        db.execute.return_value.one.return_value = (
            identity[:index] + ("wrong",) + identity[index + 1 :]
        )
        with pytest.raises(SystemExit):
            seed.run(confirm_demo=True)
    insert.assert_not_called()
    db.execute.return_value.one.return_value = identity
    seed.run(confirm_demo=True)
    insert.assert_called_once_with(db)
    assert factory.call_args.kwargs["connect_args"] == {
        "hostaddr": "127.0.0.1",
        "connect_timeout": 5,
    }
    assert factory.call_args.kwargs["hide_parameters"]


def test_demo_preserves_rows(db):
    with db.begin():
        seed._insert_demo(db)
    with db.begin():
        product = db.scalar(sa.select(Product))
        product.price_npr = 1
        product.stock = 0
        product.category_id = None

    def rows():
        return db.execute(sa.select(Product.__table__).order_by(Product.id)).all()

    before = rows()
    assert before
    db.rollback()
    with db.begin():
        seed._insert_demo(db)
    assert rows() == before


def test_success_refund_and_peer(db, client, monkeypatch):
    monkeypatch.setattr(auth, "login_window", lambda: 101)
    email = "fixture@example.com"
    password = token_urlsafe(24)
    auth.provision(db, email, password)

    def login(value):
        return client.post(
            "/api/auth/login",
            json={"email": email, "password": value},
            headers={"X-Forwarded-For": "192.0.2.1", "Forwarded": "for=192.0.2.2"},
        )

    assert login(token_urlsafe(20)).status_code == 401
    assert login(password).status_code == 200
    counters = {r.key: r.attempts for r in db.scalars(sa.select(LoginBucket))}
    assert counters == {
        auth.bucket_key("email:" + email): 1,
        auth.bucket_key("ip:testclient"): 1,
    }
