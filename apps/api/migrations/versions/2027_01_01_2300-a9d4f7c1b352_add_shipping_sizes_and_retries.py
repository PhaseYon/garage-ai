"""add shipping sizes and retries

Revision ID: a9d4f7c1b352
Revises: e7b2c4d90a15
Create Date: 2027-01-01 23:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a9d4f7c1b352"
down_revision: str | Sequence[str] | None = "e7b2c4d90a15"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SIZES = ("weight_pounds", "length_inches", "width_inches", "height_inches")


def upgrade() -> None:
    for name in SIZES:
        op.add_column("items", sa.Column(name, sa.Numeric(6, 2), nullable=True))
    op.add_column("items", sa.Column("size_source", postgresql.JSONB(), nullable=True))
    op.add_column("items", sa.Column("retry_of_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_items_retry_of_id_items"), "items", "items", ["retry_of_id"], ["id"]
    )
    op.create_index(op.f("ix_items_retry_of_id"), "items", ["retry_of_id"])
    op.drop_constraint(op.f("uq_items_garage_id"), "items")
    op.create_index(
        "uq_items_garage_id",
        "items",
        ["garage_id", "number"],
        unique=True,
        postgresql_where=sa.text("retry_of_id IS NULL"),
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM price_runs USING items
        WHERE price_runs.item_id = items.id AND items.retry_of_id IS NOT NULL
        """
    )
    op.execute("DELETE FROM items WHERE retry_of_id IS NOT NULL")
    op.drop_index("uq_items_garage_id", "items")
    op.create_unique_constraint(op.f("uq_items_garage_id"), "items", ["garage_id", "number"])
    op.drop_index(op.f("ix_items_retry_of_id"), "items")
    op.drop_constraint(op.f("fk_items_retry_of_id_items"), "items")
    op.drop_column("items", "retry_of_id")
    op.drop_column("items", "size_source")
    for name in SIZES:
        op.drop_column("items", name)
