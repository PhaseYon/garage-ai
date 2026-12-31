"""replace approval with ready and drop hints

Revision ID: d8a4c1e6b725
Revises: b6d1f7a39c20
Create Date: 2026-12-30 13:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d8a4c1e6b725"
down_revision: str | Sequence[str] | None = "b6d1f7a39c20"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LATER = ("exported", "listed", "sold", "shipped", "ended", "failed", "archived")
CONSTRAINT = op.f("ck_items_item_status")


def allow(*statuses: str) -> None:
    op.create_check_constraint(CONSTRAINT, "items", sa.column("status").in_(statuses))


def upgrade() -> None:
    op.drop_constraint(CONSTRAINT, "items")
    op.execute(
        "UPDATE items SET status = CASE WHEN category_id IS NULL "
        "OR research_state IN ('waiting', 'running') THEN 'scanned' ELSE 'ready' END "
        "WHERE status IN ('awaiting_approval', 'approved')"
    )
    allow("scanned", "ready", *LATER)
    op.drop_column("items", "research_hint")
    op.drop_column("price_runs", "hint")


def downgrade() -> None:
    op.add_column("price_runs", sa.Column("hint", sa.Text(), nullable=True))
    op.add_column("items", sa.Column("research_hint", sa.Text(), nullable=True))
    op.drop_constraint(CONSTRAINT, "items")
    op.execute("UPDATE items SET status = 'awaiting_approval' WHERE status = 'ready'")
    allow("scanned", "awaiting_approval", "approved", *LATER)
