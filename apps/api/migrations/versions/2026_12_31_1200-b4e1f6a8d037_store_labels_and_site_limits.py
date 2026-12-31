"""store labels and site limits

Revision ID: b4e1f6a8d037
Revises: a7c3d9e2f418
Create Date: 2026-12-31 12:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b4e1f6a8d037"
down_revision: str | Sequence[str] | None = "a7c3d9e2f418"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "items", sa.Column("label_count", sa.Integer(), nullable=False, server_default="0")
    )
    op.drop_index("ix_items_waiting", "items")
    time = sa.DateTime(timezone=True)
    op.create_table(
        "site_limits",
        sa.Column("site", sa.String(32), nullable=False),
        sa.Column("sent_at", sa.ARRAY(time), nullable=False, server_default="{}"),
        sa.Column("paused_until", time),
        sa.Column("month_used_up", sa.Boolean(), nullable=False, server_default="false"),
        sa.PrimaryKeyConstraint("site", name=op.f("pk_site_limits")),
    )


def downgrade() -> None:
    op.drop_table("site_limits")
    op.create_index(
        "ix_items_waiting",
        "items",
        ["research_at"],
        postgresql_where=sa.text("research_state = 'waiting'"),
    )
    op.drop_column("items", "label_count")
