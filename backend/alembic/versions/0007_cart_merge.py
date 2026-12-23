"""Durable guest cart import receipts."""

import sqlalchemy as sa

from alembic import op

revision = "0007_cart_merge"
down_revision = "0006_checkout"


def upgrade():
    op.create_table(
        "cart_merges",
        sa.Column("merge_id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("skipped", sa.Integer(), nullable=False),
    )


def downgrade():
    raise RuntimeError(
        "Forward-only: removing receipts could repeat guest cart imports."
    )
