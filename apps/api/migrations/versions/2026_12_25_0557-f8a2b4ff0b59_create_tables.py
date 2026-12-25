"""create tables

Revision ID: f8a2b4ff0b59
Revises:
Create Date: 2026-12-25 05:57:26.501561

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f8a2b4ff0b59"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "exports",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("item_count", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exports")),
    )
    op.create_table(
        "preferences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("discount_percent", sa.Integer(), nullable=False),
        sa.Column("label_cost", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_preferences")),
    )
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
                "approved",
                "exported",
                "listed",
                "sold",
                "shipped",
                "ended",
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
            "research_state",
            sa.Enum(
                "pending",
                "running",
                "ready",
                "low_confidence",
                "failed",
                name="research_state",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("research_error", sa.Text(), nullable=True),
        sa.Column("title", sa.String(length=80), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category_id", sa.String(length=16), nullable=True),
        sa.Column(
            "condition",
            sa.Enum(
                "new",
                "open_box",
                "used",
                "for_parts",
                name="condition",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("market_price", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("discount_percent", sa.Integer(), nullable=True),
        sa.Column("final_price", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("export_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["export_id"], ["exports.id"], name=op.f("fk_items_export_id_exports")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_items")),
    )
    op.create_index(op.f("ix_items_upc"), "items", ["upc"], unique=False)
    op.create_table(
        "photos",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], name=op.f("fk_photos_item_id_items")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_photos")),
    )
    op.create_index(op.f("ix_photos_item_id"), "photos", ["item_id"], unique=False)
    op.create_table(
        "price_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("hint", sa.Text(), nullable=True),
        sa.Column("comparables", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("market_price", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["item_id"], ["items.id"], name=op.f("fk_price_runs_item_id_items")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_price_runs")),
    )
    op.create_index(op.f("ix_price_runs_item_id"), "price_runs", ["item_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_price_runs_item_id"), table_name="price_runs")
    op.drop_table("price_runs")
    op.drop_index(op.f("ix_photos_item_id"), table_name="photos")
    op.drop_table("photos")
    op.drop_index(op.f("ix_items_upc"), table_name="items")
    op.drop_table("items")
    op.drop_table("preferences")
    op.drop_table("exports")
