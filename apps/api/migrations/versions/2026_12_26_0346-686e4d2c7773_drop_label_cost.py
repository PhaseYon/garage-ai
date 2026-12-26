"""drop label cost

Revision ID: 686e4d2c7773
Revises: f8a2b4ff0b59
Create Date: 2026-12-26 03:46:01.310993

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "686e4d2c7773"
down_revision: str | Sequence[str] | None = "f8a2b4ff0b59"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("preferences", "label_cost")


def downgrade() -> None:
    op.add_column(
        "preferences",
        sa.Column("label_cost", sa.Numeric(6, 2), nullable=False, server_default="8.00"),
    )
