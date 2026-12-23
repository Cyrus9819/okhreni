"""Separate archive from publication and require explicit admin grants."""

import sqlalchemy as sa
from alembic import op

revision = "0002_catalogue_management"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "products",
        sa.Column(
            "archived_at",
            sa.DateTime(timezone=True),
            sa.CheckConstraint(
                "archived_at IS NULL OR NOT is_active", name="ck_product_archive"
            ),
            nullable=True,
        ),
    )
    op.create_table(
        "admin_access",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("token_digest", sa.String(64), nullable=True),
    )
    op.create_table(
        "login_buckets",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("window", sa.Integer(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
    )
    op.create_index("ix_login_buckets_window", "login_buckets", ["window"])
    op.create_table(
        "catalogue_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False
        ),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def downgrade():
    raise RuntimeError(
        "Forward-only: preserve catalogue history, archive state and admin grants. See docs/CATALOGUE.md."
    )
