"""Add inventory_reservations table for concurrency-safe stock lifecycle.

Revision ID: 0005
Revises: 0004
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "inventory_reservations" not in set(inspector.get_table_names()):
        op.create_table(
            "inventory_reservations",
            sa.Column("order_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
            sa.Column("variant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("product_variants.id", ondelete="CASCADE"), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="active"),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("id", name="pk_inventory_reservations"),
            sa.UniqueConstraint("order_id", "variant_id", name="uq_reservation_order_variant"),
            sa.CheckConstraint("quantity > 0", name="ck_inventory_reservations_reservation_quantity_positive"),
        )
        op.create_index("ix_inventory_reservations_order_id", "inventory_reservations", ["order_id"])
        op.create_index("ix_inventory_reservations_variant_id", "inventory_reservations", ["variant_id"])
        op.create_index("ix_inventory_reservations_status", "inventory_reservations", ["status"])
        op.create_index("ix_inventory_reservations_expires_at", "inventory_reservations", ["expires_at"])


def downgrade() -> None:
    op.drop_table("inventory_reservations")
