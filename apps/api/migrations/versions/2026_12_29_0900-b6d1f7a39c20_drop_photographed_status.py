"""drop photographed status

Revision ID: b6d1f7a39c20
Revises: c3d5e8f10a42
Create Date: 2026-12-29 09:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b6d1f7a39c20"
down_revision: str | Sequence[str] | None = "c3d5e8f10a42"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUSES = (
    "scanned",
    "awaiting_approval",
    "approved",
    "exported",
    "listed",
    "sold",
    "shipped",
    "ended",
    "failed",
    "archived",
)
CONSTRAINT = op.f("ck_items_item_status")


def upgrade() -> None:
    op.execute("UPDATE items SET status = 'scanned' WHERE status = 'photographed'")
    op.drop_constraint(CONSTRAINT, "items")
    op.create_check_constraint(CONSTRAINT, "items", sa.column("status").in_(STATUSES))


def downgrade() -> None:
    op.drop_constraint(CONSTRAINT, "items")
    statuses = (*STATUSES, "photographed")
    op.create_check_constraint(CONSTRAINT, "items", sa.column("status").in_(statuses))
