"""Ephemeral loopback API for the production-bundle browser test only."""

import os
import socket
import sys
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory


def serve():
    import uvicorn
    from alembic import command
    from alembic.config import Config
    from app.db.session import SessionLocal, engine
    from app.main import app
    from app.models import Product
    from app.services.admin_access import provision
    from sqlalchemy import event

    @event.listens_for(engine, "connect")
    def enable_fk(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")

    cfg = Config()
    cfg.set_main_option(
        "script_location", str(Path(__file__).resolve().parents[1] / "alembic")
    )
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
    with SessionLocal() as db:
        provision(db, "operator@example.com", input())
        db.add(
            Product(
                name="Browser fixture",
                slug="browser-fixture",
                stock=0,
                price_npr=10,
                is_active=False,
            )
        )
        db.flush()
        db.add(
            Product(
                name="Checkout fixture",
                slug="checkout-fixture",
                stock=4,
                price_npr=25,
                is_active=True,
            )
        )
        db.commit()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        print(sock.getsockname()[1], flush=True)
        uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False)).run(
            sockets=[sock]
        )


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    with TemporaryDirectory() as tmp:
        os.chdir(tmp)
        os.environ.update(
            APP_ENV="test",
            SECRET_KEY=token_hex(32),
            DATABASE_URL="sqlite:///./browser.db",
            CORS_ORIGINS=sys.argv[1],
        )
        serve()
