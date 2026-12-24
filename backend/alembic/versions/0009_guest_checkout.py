"""Allow guest ownership without synthetic users."""

import sqlalchemy as sa
from alembic import op

revision = "0009_guest_checkout"
down_revision = "0008_operations"


def upgrade():
    # SQLite batch rebuilds can cascade on parent replacement. Refuse populated
    # dependent tables rather than risk historical lines in local test files.
    if op.get_context().dialect.name == "sqlite":
        for table in (
            "order_items",
            "reservations",
            "inventory_movements",
            "order_events",
            "held_items",
        ):
            if (
                op.get_bind()
                .execute(sa.select(sa.literal(1)).select_from(sa.table(table)).limit(1))
                .first()
            ):
                raise RuntimeError(
                    "Use a fresh SQLite test fixture or migrate PostgreSQL."
                )
    for table in ("orders", "reservations"):
        with op.batch_alter_table(table) as batch:
            batch.alter_column("user_id", existing_type=sa.Integer(), nullable=True)
            if table == "orders":
                batch.add_column(sa.Column("guest_name", sa.String(120)))
                batch.add_column(sa.Column("guest_email", sa.String(255)))
                condition = "(user_id IS NOT NULL AND guest_name IS NULL AND guest_email IS NULL) OR (user_id IS NULL AND guest_name IS NOT NULL)"
            else:
                batch.add_column(sa.Column("guest_digest", sa.String(64)))
                batch.add_column(sa.Column("review_digest", sa.String(64)))
                condition = "(user_id IS NOT NULL AND guest_digest IS NULL AND review_digest IS NULL) OR (user_id IS NULL AND guest_digest IS NOT NULL AND review_digest IS NOT NULL)"
            batch.create_check_constraint("ck_" + table + "_owner", condition)
    op.create_index("uq_guest_digest", "reservations", ["guest_digest"], unique=True)


def downgrade():
    raise RuntimeError("Forward only. Preserve guest orders and reservations.")
