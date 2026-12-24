"""Read-only Compose startup gate. Only the operator may run migrations."""

from pathlib import Path

from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory

from app.db.session import engine


def check(connection):
    expected = ScriptDirectory(
        str(Path(__file__).resolve().parents[1] / "alembic")
    ).get_heads()
    if set(MigrationContext.configure(connection).get_current_heads()) != set(expected):
        raise SystemExit(
            "Database revision mismatch. Stop writers and follow docs/OPERATIONS.md before starting the API."
        )


if __name__ == "__main__":
    with engine.connect() as conn:
        check(conn)
