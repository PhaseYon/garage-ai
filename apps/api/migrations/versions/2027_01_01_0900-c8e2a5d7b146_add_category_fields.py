"""add category fields

Revision ID: c8e2a5d7b146
Revises: b4e1f6a8d037
Create Date: 2027-01-01 09:00:00

"""

import gzip
import json
from collections.abc import Sequence
from pathlib import Path

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

import garage_ebay

revision: str = "c8e2a5d7b146"
down_revision: str | Sequence[str] | None = "b4e1f6a8d037"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DATA_FILE = Path(garage_ebay.__file__).parent / "data/category-fields.json.gz"


def upgrade() -> None:
    table = op.create_table(
        "category_fields",
        sa.Column("category_id", sa.String(16), nullable=False),
        sa.Column("required", sa.ARRAY(sa.Text()), nullable=False),
        sa.Column("suggestions", postgresql.JSONB(), nullable=False),
        sa.PrimaryKeyConstraint("category_id", name=op.f("pk_category_fields")),
    )
    op.bulk_insert(table, json.loads(gzip.decompress(DATA_FILE.read_bytes())))
    op.add_column(
        "items",
        sa.Column("specifics", postgresql.JSONB(), nullable=False, server_default="{}"),
    )
    op.execute(
        """
        UPDATE items SET specifics = (
            SELECT coalesce(jsonb_object_agg(name, null), '{}')
            FROM unnest(category_fields.required) AS name
            WHERE name NOT IN ('Brand', 'Type')
        )
        FROM category_fields WHERE category_fields.category_id = items.category_id
        """
    )


def downgrade() -> None:
    op.drop_column("items", "specifics")
    op.drop_table("category_fields")
