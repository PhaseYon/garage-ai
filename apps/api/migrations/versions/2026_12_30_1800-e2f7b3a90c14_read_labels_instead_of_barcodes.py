"""read labels instead of barcodes

Revision ID: e2f7b3a90c14
Revises: d8a4c1e6b725
Create Date: 2026-12-30 18:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e2f7b3a90c14"
down_revision: str | Sequence[str] | None = "d8a4c1e6b725"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("items", "barcode_checked", new_column_name="label_read")
    op.drop_index(op.f("ix_items_upc"), "items")
    op.drop_column("items", "upc")


def downgrade() -> None:
    op.add_column("items", sa.Column("upc", sa.String(13), nullable=False, server_default=""))
    op.alter_column("items", "upc", server_default=None)
    op.create_index(op.f("ix_items_upc"), "items", ["upc"])
    op.alter_column("items", "label_read", new_column_name="barcode_checked")
