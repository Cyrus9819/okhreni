"""Guest actions have no user account. Keep staff attribution mandatory."""

import sqlalchemy as sa
from alembic import op

revision = "0010_guest_events"
down_revision = "0009_guest_checkout"


def upgrade():
    if op.get_context().dialect.name == "sqlite" and op.get_bind().scalar(
        sa.text("SELECT count(*) FROM order_events")
    ):
        raise RuntimeError("Use fresh SQLite fixtures or upgrade PostgreSQL.")
    with op.batch_alter_table("order_events") as batch:
        batch.alter_column("actor_id", existing_type=sa.Integer(), nullable=True)
        batch.create_check_constraint(
            "ck_guest_event",
            "actor_id IS NOT NULL OR action IN ('request','receive','dispute')",
        )


def downgrade():
    raise RuntimeError("Forward only. Preserve guest activity.")
