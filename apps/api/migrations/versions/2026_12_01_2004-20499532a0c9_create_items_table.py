"""create items table

Revision ID: 20499532a0c9
Revises:
Create Date: 2026-12-01 20:04:48.950126

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20499532a0c9"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("upc", sa.String(length=13), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "scanned",
                "photographed",
                "awaiting_approval",
                "publishing",
                "listed",
                "ended",
                "sold",
                "label_pending",
                "shipped",
                "failed",
                "archived",
                name="item_status",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column(
            "match_state",
            sa.Enum(
                "pending",
                "matched",
                "failed",
                name="match_state",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column(
            "price_state",
            sa.Enum(
                "queued",
                "researching",
                "ready",
                "low_confidence",
                "failed",
                name="price_state",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column(
            "strategy",
            sa.Enum(
                "fast",
                "patient",
                "dynamic",
                name="strategy",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=True,
        ),
        sa.Column("sku", sa.String(length=64), nullable=True),
        sa.Column("epid", sa.String(length=32), nullable=True),
        sa.Column("title", sa.String(length=80), nullable=True),
        sa.Column("category_id", sa.String(length=16), nullable=True),
        sa.Column("aspects", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("condition", sa.String(length=32), nullable=True),
        sa.Column("final_price", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("listed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ebay_offer_id", sa.String(length=64), nullable=True),
        sa.Column("ebay_listing_id", sa.String(length=64), nullable=True),
        sa.Column("ebay_order_id", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_items")),
        sa.UniqueConstraint("sku", name=op.f("uq_items_sku")),
    )
    op.create_index(op.f("ix_items_upc"), "items", ["upc"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_items_upc"), table_name="items")
    op.drop_table("items")
