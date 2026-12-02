"""Alembic environment: how migrations connect to the database.

Alembic runs this file on every command (upgrade, downgrade, revision). It decides which
database to use and gives Alembic our models for --autogenerate to compare against.
"""

from logging.config import fileConfig  # sets up logging from alembic.ini

from alembic import context  # the running Alembic command: its config and helpers
from sqlalchemy import create_engine, pool  # connect to the database

from garage_ebay.config import get_settings  # DATABASE_URL from .env / environment
from garage_ebay.models import Base  # all our tables, via Base.metadata

config = context.config  # the settings from alembic.ini, plus anything passed in code

# Turn on Alembic's log output, except when tests ask it not to (keeps test output clean)
if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

# Autogenerate compares the database with these models
target_metadata = Base.metadata


def database_url() -> str:
    # Tests pass their own database in config.attributes; otherwise use .env / environment
    url = config.attributes.get("database_url")
    return url if isinstance(url, str) else get_settings().database_url


def run_migrations_offline() -> None:
    """Print the SQL instead of running it (alembic upgrade head --sql)."""
    context.configure(
        url=database_url(),
        target_metadata=target_metadata,
        literal_binds=True,  # write values into the SQL text, since nothing runs it here
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Connect and run the migrations, all inside one transaction."""
    # NullPool: open one connection and close it after; a pool is pointless for a one-off
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        # Postgres can undo table changes in a transaction: a failed migration leaves
        # the database as it was, not half-changed
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
