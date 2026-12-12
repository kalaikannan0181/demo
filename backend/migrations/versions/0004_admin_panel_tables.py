"""Add price history, homepage CMS, store settings, notifications, notes, and user verification fields.

Revision ID: 0004
Revises: 0003
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    existing_tables = set(inspector.get_table_names())

    user_cols = {c["name"] for c in inspector.get_columns("users")}
    if "is_mobile_verified" not in user_cols:
        op.add_column("users", sa.Column("is_mobile_verified", sa.Boolean(), nullable=False, server_default=sa.false()))
    if "email_verified_at" not in user_cols:
        op.add_column("users", sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True))
    if "mobile_verified_at" not in user_cols:
        op.add_column("users", sa.Column("mobile_verified_at", sa.DateTime(timezone=True), nullable=True))
    if "suspended_reason" not in user_cols:
        op.add_column("users", sa.Column("suspended_reason", sa.String(length=240), nullable=True))

    rev_cols = {c["name"] for c in inspector.get_columns("reviews")}
    if "admin_reply" not in rev_cols:
        op.add_column("reviews", sa.Column("admin_reply", sa.Text(), nullable=True))

    for table_name, fn in [
        (
            "price_history",
            lambda: op.create_table(
                "price_history",
                sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("previous_original_price", sa.Numeric(12, 2), nullable=False),
                sa.Column("new_original_price", sa.Numeric(12, 2), nullable=False),
                sa.Column("previous_selling_price", sa.Numeric(12, 2), nullable=False),
                sa.Column("new_selling_price", sa.Numeric(12, 2), nullable=False),
                sa.Column("reason", sa.String(length=240), nullable=True),
                sa.Column("admin_user_id", postgresql.UUID(as_uuid=True), nullable=True),
                sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.PrimaryKeyConstraint("id"),
            ),
        ),
        (
            "homepage_blocks",
            lambda: op.create_table(
                "homepage_blocks",
                sa.Column("section_key", sa.String(length=60), nullable=False),
                sa.Column("eyebrow", sa.String(length=120), nullable=True),
                sa.Column("title", sa.String(length=200), nullable=False),
                sa.Column("subtitle", sa.Text(), nullable=True),
                sa.Column("cta_label", sa.String(length=80), nullable=True),
                sa.Column("cta_url", sa.String(length=240), nullable=True),
                sa.Column("media_url", sa.Text(), nullable=True),
                sa.Column("media_type", sa.String(length=20), nullable=False, server_default="image"),
                sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
                sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.true()),
                sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.PrimaryKeyConstraint("id"),
                sa.UniqueConstraint("section_key"),
            ),
        ),
        (
            "store_settings",
            lambda: op.create_table(
                "store_settings",
                sa.Column("key", sa.String(length=80), nullable=False),
                sa.Column("value", sa.Text(), nullable=False),
                sa.Column("category", sa.String(length=40), nullable=False, server_default="general"),
                sa.Column("description", sa.String(length=240), nullable=True),
                sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
                sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.PrimaryKeyConstraint("id"),
                sa.UniqueConstraint("key"),
            ),
        ),
        (
            "admin_notifications",
            lambda: op.create_table(
                "admin_notifications",
                sa.Column("category", sa.String(length=40), nullable=False),
                sa.Column("title", sa.String(length=160), nullable=False),
                sa.Column("message", sa.Text(), nullable=False),
                sa.Column("resource_id", sa.String(length=120), nullable=True),
                sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
                sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
                sa.PrimaryKeyConstraint("id"),
            ),
        ),
        (
            "customer_notes",
            lambda: op.create_table(
                "customer_notes",
                sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column("author_admin_id", postgresql.UUID(as_uuid=True), nullable=True),
                sa.Column("note", sa.Text(), nullable=False),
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
        "customer_notes",
        "admin_notifications",
        "store_settings",
        "homepage_blocks",
        "price_history",
    ]:
        op.drop_table(table_name)
