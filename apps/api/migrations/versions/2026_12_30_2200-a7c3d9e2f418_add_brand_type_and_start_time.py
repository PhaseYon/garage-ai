"""add brand, type and start time

Revision ID: a7c3d9e2f418
Revises: e2f7b3a90c14
Create Date: 2026-12-30 22:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a7c3d9e2f418"
down_revision: str | Sequence[str] | None = "e2f7b3a90c14"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("items", sa.Column("brand", sa.String(65)))
    op.add_column("items", sa.Column("item_type", sa.String(65)))
    op.add_column("exports", sa.Column("starts_at", sa.DateTime(timezone=True)))
    op.execute("UPDATE items SET status = 'scanned' WHERE status = 'ready'")


def downgrade() -> None:
    op.drop_column("exports", "starts_at")
    op.drop_column("items", "item_type")
    op.drop_column("items", "brand")
