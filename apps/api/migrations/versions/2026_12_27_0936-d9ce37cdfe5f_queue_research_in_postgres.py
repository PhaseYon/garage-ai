"""queue research in postgres

Revision ID: d9ce37cdfe5f
Revises: 686e4d2c7773
Create Date: 2026-12-27 09:36:25.553590

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d9ce37cdfe5f"
down_revision: str | Sequence[str] | None = "686e4d2c7773"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_STATES = ("pending", "running", "ready", "low_confidence", "failed")
NEW_STATES = (*OLD_STATES, "waiting", "needs_name")


def allow_states(states: tuple[str, ...]) -> None:
    op.drop_constraint("research_state", "items", type_="check")
    op.create_check_constraint("research_state", "items", sa.column("research_state").in_(states))


def upgrade() -> None:
    allow_states(NEW_STATES)
    op.add_column("items", sa.Column("research_hint", sa.Text(), nullable=True))
    op.add_column("items", sa.Column("research_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "items", sa.Column("research_tries", sa.Integer(), server_default="0", nullable=False)
    )
    op.add_column(
        "items", sa.Column("barcode_checked", sa.Boolean(), server_default="false", nullable=False)
    )
    op.add_column("items", sa.Column("product_name", sa.Text(), nullable=True))
    op.create_index(
        "ix_items_waiting",
        "items",
        ["research_at"],
        unique=False,
        postgresql_where=sa.text("research_state = 'waiting'"),
    )
    op.add_column("price_runs", sa.Column("reasoning", sa.Text(), nullable=True))


def downgrade() -> None:
    op.execute(
        "UPDATE items SET research_state = 'pending' "
        "WHERE research_state IN ('waiting', 'needs_name')"
    )
    allow_states(OLD_STATES)
    op.drop_column("price_runs", "reasoning")
    op.drop_index(
        "ix_items_waiting",
        table_name="items",
        postgresql_where=sa.text("research_state = 'waiting'"),
    )
    op.drop_column("items", "product_name")
    op.drop_column("items", "barcode_checked")
    op.drop_column("items", "research_tries")
    op.drop_column("items", "research_at")
    op.drop_column("items", "research_hint")
