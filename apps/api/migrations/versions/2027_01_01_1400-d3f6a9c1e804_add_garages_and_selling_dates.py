"""add garages and selling dates

Revision ID: d3f6a9c1e804
Revises: c8e2a5d7b146
Create Date: 2027-01-01 14:00:00

"""

import os
import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from garage_ebay.config import get_settings

revision: str = "d3f6a9c1e804"
down_revision: str | Sequence[str] | None = "c8e2a5d7b146"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUSES = ("scanned", "ready", "exported", "listed", "sold", "shipped", "ended", "failed")
CONSTRAINT = op.f("ck_items_item_status")
OWNED = ("items", "exports", "members")
PRICES = ("exported_price", "sold_price", "shipping_cost")
DATES = ("listed_at", "sold_at", "shipped_at", "archived_at")


def start_first_garage() -> None:
    connection = op.get_bind()
    ships_from = os.environ.get("SHIPS_FROM", "")
    used = any(connection.scalar(sa.text(f"SELECT EXISTS (SELECT FROM {t})")) for t in OWNED)
    if not used and not ships_from:
        return
    settings = get_settings()
    owner = "this computer" if settings.auth == "local" else (settings.owner_email or "").lower()
    first = {"id": uuid.uuid7(), "ships_from": ships_from, "owner": owner}
    connection.execute(
        sa.text(
            """
            INSERT INTO garages (id, name, ships_from, discount_percent, last_number)
            VALUES (
                :id, 'My garage', :ships_from,
                coalesce((SELECT discount_percent FROM preferences), 20),
                (SELECT count(*) FROM items)
            )
            """
        ),
        first,
    )
    for table in OWNED:
        connection.execute(sa.text(f"UPDATE {table} SET garage_id = :id"), first)
    if owner:
        connection.execute(
            sa.text(
                """
                INSERT INTO members (garage_id, email, role) VALUES (:id, :owner, 'admin')
                ON CONFLICT (email) DO UPDATE SET role = 'admin'
                """
            ),
            first,
        )


def upgrade() -> None:
    op.create_table(
        "garages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("ships_from", sa.String(100), nullable=False),
        sa.Column("discount_percent", sa.Integer(), nullable=False),
        sa.Column("monthly_goal", sa.Numeric(10, 2), nullable=True),
        sa.Column("last_number", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_garages")),
    )
    op.create_table(
        "rate_limits",
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("used", sa.Integer(), nullable=False),
        sa.Column("resets_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_rate_limits")),
    )
    for table in OWNED:
        op.add_column(table, sa.Column("garage_id", sa.Uuid(), nullable=True))
    op.add_column("members", sa.Column("joined_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("items", sa.Column("number", sa.Integer(), nullable=True))
    op.add_column("items", sa.Column("shelf", sa.String(40), nullable=True))
    for name in PRICES:
        op.add_column("items", sa.Column(name, sa.Numeric(10, 2), nullable=True))
    for name in DATES:
        op.add_column("items", sa.Column(name, sa.DateTime(timezone=True), nullable=True))

    start_first_garage()
    op.execute(
        """
        UPDATE items SET number = numbered.number
        FROM (SELECT id, row_number() OVER (ORDER BY created_at, id) AS number FROM items)
            AS numbered
        WHERE numbered.id = items.id
        """
    )
    op.execute(
        """
        UPDATE items SET
            exported_price = CASE WHEN export_id IS NOT NULL THEN final_price END,
            listed_at = CASE WHEN status IN ('listed', 'sold', 'shipped', 'ended')
                THEN updated_at END,
            sold_at = CASE WHEN status IN ('sold', 'shipped') THEN updated_at END,
            shipped_at = CASE WHEN status = 'shipped' THEN updated_at END,
            archived_at = CASE WHEN status = 'archived' THEN updated_at END,
            status = CASE WHEN status = 'archived' THEN 'scanned' ELSE status END
        """
    )

    for table in OWNED:
        op.alter_column(table, "garage_id", nullable=False)
        op.create_foreign_key(
            op.f(f"fk_{table}_garage_id_garages"), table, "garages", ["garage_id"], ["id"]
        )
    op.alter_column("items", "number", nullable=False)
    op.create_unique_constraint(op.f("uq_items_garage_id"), "items", ["garage_id", "number"])
    op.create_index(op.f("ix_items_export_id"), "items", ["export_id"])
    op.create_index(op.f("ix_exports_garage_id"), "exports", ["garage_id"])
    op.drop_constraint(op.f("pk_members"), "members")
    op.create_primary_key(op.f("pk_members"), "members", ["garage_id", "email"])
    op.create_index(op.f("ix_members_email"), "members", ["email"])
    op.drop_constraint(CONSTRAINT, "items")
    op.create_check_constraint(CONSTRAINT, "items", sa.column("status").in_(STATUSES))
    op.drop_table("preferences")


def downgrade() -> None:
    op.create_table(
        "preferences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("discount_percent", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_preferences")),
    )
    op.execute(
        "INSERT INTO preferences SELECT 1, min(discount_percent) FROM garages HAVING count(*) > 0"
    )
    op.drop_constraint(CONSTRAINT, "items")
    op.execute("UPDATE items SET status = 'archived' WHERE archived_at IS NOT NULL")
    op.execute("UPDATE items SET final_price = exported_price WHERE exported_price IS NOT NULL")
    op.create_check_constraint(
        CONSTRAINT, "items", sa.column("status").in_((*STATUSES, "archived"))
    )
    op.drop_index(op.f("ix_members_email"), "members")
    op.drop_constraint(op.f("pk_members"), "members")
    op.execute("DELETE FROM members a USING members b WHERE a.email = b.email AND a.ctid > b.ctid")
    op.create_primary_key(op.f("pk_members"), "members", ["email"])
    op.drop_index(op.f("ix_exports_garage_id"), "exports")
    op.drop_index(op.f("ix_items_export_id"), "items")
    op.drop_constraint(op.f("uq_items_garage_id"), "items")
    for name in (*DATES, *PRICES, "shelf", "number"):
        op.drop_column("items", name)
    op.drop_column("members", "joined_at")
    for table in OWNED:
        op.drop_constraint(op.f(f"fk_{table}_garage_id_garages"), table)
        op.drop_column(table, "garage_id")
    op.drop_table("rate_limits")
    op.drop_table("garages")
