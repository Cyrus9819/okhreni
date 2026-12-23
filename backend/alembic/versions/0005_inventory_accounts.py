"""Add inventory history and saved addresses without backfilling historical events."""

import sqlalchemy as sa
from alembic import op

revision = "0005_inventory_accounts"
down_revision = "0004_admin_revocation"
branch_labels = depends_on = None


def upgrade():
    op.add_column(
        "products",
        sa.Column(
            "low_stock_threshold",
            sa.Integer(),
            sa.CheckConstraint("low_stock_threshold >= 0", name="ck_threshold"),
            nullable=False,
            server_default="5",
        ),
    )
    op.add_column(
        "users",
        sa.Column("session_version", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_orders_owner_date", "orders", ["user_id", "created_at", "id"])
    op.create_table(
        "inventory_movements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False
        ),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id")),
        *[
            sa.Column(k, sa.Integer(), nullable=False)
            for k in ("before_qty", "delta", "after_qty")
        ],
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "after_qty >= 0 AND delta <> 0 AND after_qty = before_qty + delta AND length(trim(reason)) > 0",
            name="ck_movement_amount",
        ),
        sa.CheckConstraint(
            "(kind = 'order' AND actor_id IS NULL AND order_id IS NOT NULL AND delta < 0) OR (actor_id IS NOT NULL AND order_id IS NULL AND (kind = 'set' OR (kind = 'increase' AND delta > 0) OR (kind = 'decrease' AND delta < 0)))",
            name="ck_movement_source",
        ),
    )
    op.create_index(
        "ix_movements_product_date",
        "inventory_movements",
        ["product_id", "created_at", "id"],
    )
    op.create_index("ix_movements_date", "inventory_movements", ["created_at", "id"])
    op.create_table(
        "customer_addresses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        *[
            sa.Column(k, sa.String(120), nullable=False)
            for k in ("recipient", "province", "district", "municipality")
        ],
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("ward", sa.Integer(), nullable=False),
        sa.Column("locality", sa.String(200), nullable=False),
        sa.Column("instructions", sa.String(500), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.CheckConstraint("ward BETWEEN 1 AND 99", name="ck_address_ward"),
    )
    op.create_index("ix_customer_addresses_user_id", "customer_addresses", ["user_id"])
    op.create_index(
        "uq_address_default",
        "customer_addresses",
        ["user_id"],
        unique=True,
        sqlite_where=sa.text("is_default"),
        postgresql_where=sa.text("is_default"),
    )
    changed = "OLD.role <> NEW.role OR OLD.is_active <> NEW.is_active OR OLD.hashed_password <> NEW.hashed_password"
    if op.get_context().dialect.name == "sqlite":
        op.execute(f"""CREATE TRIGGER revoke_customer AFTER UPDATE OF role,is_active,hashed_password ON users
        WHEN {changed} BEGIN UPDATE users SET session_version=OLD.session_version+1 WHERE id=NEW.id; END""")
    else:
        op.execute("""CREATE FUNCTION revoke_customer() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN NEW.session_version := OLD.session_version+1; RETURN NEW; END $$""")
        op.execute(f"""CREATE TRIGGER revoke_customer BEFORE UPDATE OF role,is_active,hashed_password ON users
        FOR EACH ROW WHEN ({changed}) EXECUTE FUNCTION revoke_customer()""")


def downgrade():
    raise RuntimeError(
        "Forward-only: preserve addresses, revocations and stock history."
    )
