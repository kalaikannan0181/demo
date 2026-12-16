from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import settings
from app.database.base import Base
from app import models  # noqa: F401

migration_url = settings.effective_migration_database_url
config = context.config
config.set_main_option("sqlalchemy.url", migration_url.replace("%", "%%"))
if config.config_file_name:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=migration_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connect_args: dict = {}
    is_hosted_supabase = ".supabase.co" in migration_url or ".supabase.com" in migration_url
    if settings.DATABASE_SSL_MODE and not migration_url.startswith("sqlite") and "sslmode=" not in migration_url:
        connect_args["sslmode"] = settings.DATABASE_SSL_MODE
    elif (
        (is_hosted_supabase or settings.APP_ENV == "production")
        and not migration_url.startswith("sqlite")
        and "sslmode=" not in migration_url
    ):
        if not any(h in migration_url for h in ("@localhost", "@127.0.0.1", "@postgres:")):
            connect_args["sslmode"] = "require"
    connectable = create_engine(
        migration_url,
        poolclass=pool.NullPool,
        connect_args=connect_args,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
