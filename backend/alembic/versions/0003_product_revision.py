"""Optimistic concurrency for administrator catalogue changes."""

import sqlalchemy as sa
from alembic import op

revision = "0003_product_revision"
down_revision = "0002_catalogue_management"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "products",
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
    )


def downgrade():
    raise RuntimeError(
        "Forward-only: preserve product revisions. See docs/CATALOGUE.md."
    )
