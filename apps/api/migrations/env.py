"""Alembic environment: how migrations connect to the database.

Alembic runs this file on every command (upgrade, downgrade, revision). It decides which
database to use and gives Alembic our models for --autogenerate to compare against.
"""

# What: sets up Python logging from a config file.
# Used for: applies the [loggers] section of alembic.ini.
# Why: so `alembic upgrade` prints each migration as it runs.
from logging.config import fileConfig

# What: the running Alembic command's context: its settings and helpers.
# Used for: context.config (settings), context.configure() and run_migrations().
# Why: this is how env.py talks to Alembic.
from alembic import context

# What: SQLAlchemy's engine constructor, and its connection-pool options.
# Used for: connecting to the database to run migrations.
# Why: migrations use the same driver and URL format as the app.
from sqlalchemy import create_engine, pool

# What: the app's settings, and the base class that knows every table.
# Used for: DATABASE_URL, and Base.metadata for autogenerate.
# Why: migrations hit the same database as the app, with no separate config.
from garage_ebay.config import get_settings
from garage_ebay.models import Base

# What: Alembic's settings: alembic.ini plus anything passed in from code.
# Used for: reading options, and config.attributes from the tests.
# Why: config.attributes lets tests pass values in without editing files.
config = context.config

# What: turns on Alembic's log output.
# Used for: lines like "Running upgrade -> 20499532a0c9, create items table".
# Why: skipped when tests set configure_logger=False, to keep test output clean.
if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

# What: the full list of our tables and columns.
# Used for: `alembic revision --autogenerate` compares it with the real database.
# Why: that comparison is how Alembic drafts a migration for us.
target_metadata = Base.metadata


# What: picks which database to migrate.
# Used for: tests pass their own (garage_ebay_test); otherwise DATABASE_URL from .env.
# Why: tests must never migrate your dev database by accident.
# Syntax: `url if isinstance(url, str) else ...` -> use url if it's text, else the fallback.
def database_url() -> str:
    url = config.attributes.get("database_url")
    return url if isinstance(url, str) else get_settings().database_url


# What: "offline" mode: prints the SQL instead of running it.
# Used for: `alembic upgrade head --sql` -> review the exact SQL before running it.
# Why: useful for checking what a migration will do to a real (production) database.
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


# What: "online" mode: connects and runs the migrations. The normal case.
# Used for: `alembic upgrade head`, `alembic downgrade -1`, and the test setup.
# Why: everything runs in one transaction; Postgres can undo table changes, so a
#   failed migration leaves the database as it was, not half-changed.
def run_migrations_online() -> None:
    """Connect and run the migrations, all inside one transaction."""
    # NullPool: open one connection and close it after; a pool is pointless for a one-off
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


# What: chooses the mode.
# Used for: --sql on the command line -> offline; otherwise online.
# Why: Alembic decides the mode; this file only runs the matching function.
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
