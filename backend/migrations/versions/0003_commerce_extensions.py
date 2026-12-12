"""Add collections, media types, wishlists, audit logs, and order lifecycle tables.

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    existing_tables = set(inspector.get_table_names())

    if "collections" not in existing_tables:
        op.create_table(
            "collections",
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("slug", sa.String(length=140), nullable=False),
            sa.Column("kicker", sa.String(length=180), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("image_url", sa.Text(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("name"),
            sa.UniqueConstraint("slug"),
        )

    cat_cols = {c["name"] for c in inspector.get_columns("categories")}
    if "tax_rate" not in cat_cols:
        op.add_column(
            "categories",
            sa.Column("tax_rate", sa.Numeric(5, 4), nullable=False, server_default="0.0500"),
        )

    prod_cols = {c["name"] for c in inspector.get_columns("products")}
    if "collection_id" not in prod_cols:
        op.add_column("products", sa.Column("collection_id", postgresql.UUID(as_uuid=True), nullable=True))
    if "tax_rate_override" not in prod_cols:
        op.add_column("products", sa.Column("tax_rate_override", sa.Numeric(5, 4), nullable=True))

    img_cols = {c["name"] for c in inspector.get_columns("product_images")}
    if "media_type" not in img_cols:
        op.add_column(
            "product_images",
            sa.Column("media_type", sa.String(length=20), nullable=False, server_default="image"),
        )
    if "poster_url" not in img_cols:
        op.add_column("product_images", sa.Column("poster_url", sa.Text(), nullable=True))

    addr_cols = {c["name"] for c in inspector.get_columns("addresses")}
    if "latitude" not in addr_cols:
        op.add_column("addresses", sa.Column("latitude", sa.Numeric(10, 7), nullable=True))
    if "longitude" not in addr_cols:
        op.add_column("addresses", sa.Column("longitude", sa.Numeric(10, 7), nullable=True))

    oi_cols = {c["name"] for c in inspector.get_columns("order_items")}
    if "tax_rate" not in oi_cols:
        op.add_column(
            "order_items",
            sa.Column("tax_rate", sa.Numeric(5, 4), nullable=False, server_default="0.0500"),
        )
    if "tax_amount" not in oi_cols:
        op.add_column(
            "order_items",
            sa.Column("tax_amount", sa.Numeric(12, 2), nullable=False, server_default="0.00"),
        )

    for table_name, fn in [
        (
            "inventory_movements",
            lambda: op.create_table(
                "inventory_movements",
                sa.Column("variant_id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("change_amount", sa.Integer(), nullable=False),
                sa.Column("reason", sa.String(length=60), nullable=False),
                sa.Column("reference_id", sa.String(length=120), nullable=True),
                sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
                sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.PrimaryKeyConstraint("id"),
            ),
        ),
        (
            "wishlists",
            lambda: op.create_table(
                "wishlists",
                sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.PrimaryKeyConstraint("id"),
                sa.UniqueConstraint("user_id"),
            ),
        ),
        (
            "wishlist_items",
            lambda: op.create_table(
                "wishlist_items",
                sa.Column("wishlist_id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.PrimaryKeyConstraint("id"),
                sa.UniqueConstraint("wishlist_id", "product_id", name="uq_wishlist_product"),
            ),
        ),
        (
            "order_status_history",
            lambda: op.create_table(
                "order_status_history",
                sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("from_status", sa.String(length=40), nullable=True),
                sa.Column("to_status", sa.String(length=40), nullable=False),
                sa.Column("note", sa.Text(), nullable=True),
                sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
                sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.PrimaryKeyConstraint("id"),
            ),
        ),
        (
            "payment_webhook_events",
            lambda: op.create_table(
                "payment_webhook_events",
                sa.Column("provider", sa.String(length=30), nullable=False),
                sa.Column("event_id", sa.String(length=160), nullable=False),
                sa.Column("event_type", sa.String(length=80), nullable=False),
                sa.Column("payload_hash", sa.String(length=64), nullable=False),
                sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
                sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.PrimaryKeyConstraint("id"),
                sa.UniqueConstraint("event_id"),
            ),
        ),
        (
            "coupon_redemptions",
            lambda: op.create_table(
                "coupon_redemptions",
                sa.Column("coupon_id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.PrimaryKeyConstraint("id"),
            ),
        ),
        (
            "admin_audit_logs",
            lambda: op.create_table(
                "admin_audit_logs",
                sa.Column("admin_user_id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("action", sa.String(length=80), nullable=False),
                sa.Column("resource_type", sa.String(length=60), nullable=False),
                sa.Column("resource_id", sa.String(length=120), nullable=True),
                sa.Column("details", sa.Text(), nullable=True),
                sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.PrimaryKeyConstraint("id"),
            ),
        ),
    ]:
        if table_name not in existing_tables:
            fn()


def downgrade() -> None:
    for table_name in [
        "admin_audit_logs",
        "coupon_redemptions",
        "payment_webhook_events",
        "order_status_history",
        "wishlist_items",
        "wishlists",
        "inventory_movements",
        "collections",
    ]:
        op.drop_table(table_name)
