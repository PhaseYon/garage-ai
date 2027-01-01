"""number the exports

Revision ID: e7b2c4d90a15
Revises: d3f6a9c1e804
Create Date: 2027-01-01 19:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e7b2c4d90a15"
down_revision: str | Sequence[str] | None = "d3f6a9c1e804"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("exports", sa.Column("batch", sa.Integer(), nullable=True))
    op.add_column("garages", sa.Column("last_batch", sa.Integer(), nullable=True))
    op.execute(
        """
        UPDATE exports SET batch = numbered.batch
        FROM (
            SELECT id, row_number() OVER (PARTITION BY garage_id ORDER BY created_at, id) AS batch
            FROM exports
        ) AS numbered
        WHERE numbered.id = exports.id
        """
    )
    op.execute(
        """
        UPDATE garages SET last_batch =
            (SELECT count(*) FROM exports WHERE exports.garage_id = garages.id)
        """
    )
    op.alter_column("exports", "batch", nullable=False)
    op.alter_column("garages", "last_batch", nullable=False)
    op.create_unique_constraint(op.f("uq_exports_garage_id"), "exports", ["garage_id", "batch"])


def downgrade() -> None:
    op.drop_constraint(op.f("uq_exports_garage_id"), "exports")
    op.drop_column("garages", "last_batch")
    op.drop_column("exports", "batch")
