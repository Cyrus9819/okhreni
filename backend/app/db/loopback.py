"""Shared transport safeguards for disposable PostgreSQL databases."""

from sqlalchemy import create_engine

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
    "PGPASSFILE",
    "PGPASSWORD",
)


def loopback_engine(url, env, factory=create_engine):
    conflicts = [key for key in DRIVER_OVERRIDES if env.get(key)]
    if conflicts:
        raise ValueError(
            "Unsafe PostgreSQL configuration: remove " + ", ".join(conflicts)
        )
    if (
        url.drivername != "postgresql+psycopg"
        or url.host != "127.0.0.1"
        or url.query
        or url.port is None
        or not 0 < url.port <= 65535
    ):
        raise ValueError("Expected a dedicated PostgreSQL loopback endpoint")
    return factory(
        url,
        connect_args={"hostaddr": "127.0.0.1", "connect_timeout": 5},
        hide_parameters=True,
    )
