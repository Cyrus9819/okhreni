"""Add operational state and immutable order events. Preserve historical rows."""

import sqlalchemy as sa
from alembic import op

revision = "0008_operations"
down_revision = "0007_cart_merge"


def upgrade():
    for name in ("dispatch_eligible_at", "dispatched_at", "received_at", "updated_at"):
        op.add_column("orders", sa.Column(name, sa.DateTime(timezone=True)))
    op.add_column(
        "orders", sa.Column("version", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column("orders", sa.Column("request_status", sa.String(30)))
    op.add_column("orders", sa.Column("decision", sa.String(500)))
    op.add_column(
        "orders",
        sa.Column("disputed", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_orders_state_date", "orders", ["status", "created_at"])
    op.create_table(
        "order_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("payment_status", sa.String(30), nullable=False),
        sa.Column("note", sa.String(500)),
        sa.Column("reference", sa.String(100)),
        sa.Column("amount", sa.Integer()),
        sa.Column("related_id", sa.Integer(), sa.ForeignKey("order_events.id")),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("order_id", "version", name="uq_order_version"),
        sa.CheckConstraint("amount IS NULL OR amount >= 0", name="ck_event_amount"),
        sa.CheckConstraint("version > 0", name="ck_event_version"),
    )
    once = sa.text("action IN ('verify','receive','dispatch','reconcile','approve')")
    op.create_index(
        "uq_order_once",
        "order_events",
        ["order_id", "action"],
        unique=True,
        postgresql_where=once,
        sqlite_where=once,
    )
    settled = sa.text("action='refund_sent'")
    op.create_index(
        "uq_refund_sent",
        "order_events",
        ["related_id"],
        unique=True,
        postgresql_where=settled,
        sqlite_where=settled,
    )
    op.create_index(
        "uq_refund_reference",
        "order_events",
        ["order_id", "reference"],
        unique=True,
        postgresql_where=settled,
        sqlite_where=settled,
    )


def downgrade():
    raise RuntimeError("Forward only. Preserve delivery, payment and refund evidence.")
