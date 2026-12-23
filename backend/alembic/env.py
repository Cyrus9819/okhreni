from logging.config import fileConfig

from alembic import context
from app.core.config import settings
from app.db.base import Base
from app.models import order, product, user  # noqa: F401
from sqlalchemy import create_engine, make_url, pool

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


def migration_url():
    try:
        return make_url(settings.database_url)
    except Exception:
        raise RuntimeError("Invalid migration database configuration") from None


def run_migrations_offline():
    context.configure(
        url=migration_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def migrate(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    # A caller can own the outer transaction, including all migration DDL.
    supplied = config.attributes.get("connection")
    if supplied is not None:
        migrate(supplied)
        return
    # Keep the URL out of ConfigParser, including percent-encoded credentials.
    try:
        engine = create_engine(
            migration_url(), poolclass=pool.NullPool, hide_parameters=True
        )
        connection = engine.connect()
    except Exception:
        raise RuntimeError(
            "Migration database connection failed. Check configuration and access."
        ) from None
    with connection:
        migrate(connection)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
