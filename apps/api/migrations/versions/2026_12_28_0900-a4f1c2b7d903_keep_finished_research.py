"""keep finished research

Revision ID: a4f1c2b7d903
Revises: d9ce37cdfe5f
Create Date: 2026-12-28 09:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a4f1c2b7d903"
down_revision: str | Sequence[str] | None = "d9ce37cdfe5f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("items", sa.Column("research_findings", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("items", "research_findings")
