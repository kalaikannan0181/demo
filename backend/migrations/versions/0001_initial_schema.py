"""Initial commerce schema.

Revision ID: 0001
Revises:
"""
from alembic import op

from app.database.base import Base
from app import models  # noqa: F401

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # This migration predates Phase 5. Keep later authentication tables out of
    # the original schema snapshot even though current model metadata includes them.
    initial_tables = [
        table
        for name, table in Base.metadata.tables.items()
        if name not in {"auth_sessions", "password_reset_tokens"}
    ]
    Base.metadata.create_all(bind=op.get_bind(), tables=initial_tables, checkfirst=False)


def downgrade() -> None:
    initial_tables = [
        table
        for name, table in Base.metadata.tables.items()
        if name not in {"auth_sessions", "password_reset_tokens"}
    ]
    Base.metadata.drop_all(bind=op.get_bind(), tables=initial_tables, checkfirst=False)
