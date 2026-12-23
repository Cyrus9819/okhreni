"""Customer carts and expiring allocations. No historical data rewrite."""

import sqlalchemy as sa
from alembic import op

revision = "0006_checkout"
down_revision = "0005_inventory_accounts"


def upgrade():
    def key(name, target):
        return sa.Column(
            name, sa.Integer(), sa.ForeignKey(target + ".id"), primary_key=True
        )

    def quantity():
        return sa.Column(
            "quantity",
            sa.Integer(),
            sa.CheckConstraint("quantity BETWEEN 1 AND 30"),
            nullable=False,
        )

    op.create_table(
        "cart_items", key("user_id", "users"), key("product_id", "products"), quantity()
    )
    op.create_table(
        "reservations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("expires", sa.BigInteger(), nullable=False),
        sa.Column("grace_until", sa.BigInteger()),
        sa.Column("state", sa.String(12), nullable=False),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), unique=True),
        sa.CheckConstraint(
            "(state='converted' AND order_id IS NOT NULL) OR (state IN ('active','expired','released') AND order_id IS NULL)"
        ),
    )
    where = sa.text("state='active'")
    op.create_index(
        "uq_active_checkout",
        "reservations",
        ["user_id"],
        unique=True,
        postgresql_where=where,
        sqlite_where=where,
    )
    op.create_table(
        "held_items",
        key("reservation_id", "reservations"),
        key("product_id", "products"),
        quantity(),
        sa.Column(
            "price_npr", sa.Integer(), sa.CheckConstraint("price_npr>0"), nullable=False
        ),
        sa.Column("revision", sa.Integer(), nullable=False),
    )
    op.create_index("ix_held_items_product_id", "held_items", ["product_id"])
    op.add_column(
        "orders",
        sa.Column(
            "delivery_pending", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )


def downgrade():
    raise RuntimeError(
        "Forward-only: retain carts, allocations and order replay history"
    )
