"""Alembic environment: how migrations connect to the database.

DEVELOPER NOTICE: the big-picture ideas behind this file
--------------------------------------------------------
Schema. The structure of the database: which tables exist, their columns, types and
rules. Not the data itself.

Migration. A small script that changes the schema by one step, e.g. "create the items
table" or "add a match_error column". Migrations live in migrations/versions/ and are
committed like code, so every database (your laptop, tests, Supabase) gets the same
changes in the same order.

Revision chain. Each migration has an id and names the one before it. The database
records which id it's at (in a table called alembic_version), so `alembic upgrade head`
applies only what it hasn't had. head = the newest migration; base = before the first.

Upgrade and downgrade. Every migration can be applied (upgrade) and undone (downgrade),
so a bad change can be rolled back.

Autogenerate. `alembic revision --autogenerate -m "..."` compares models.py with the real
database and drafts a migration for the difference. Always read the draft: it can't tell
a renamed column from a deleted one plus a new one, and would lose the data.

This file runs on every Alembic command: it picks the database and hands Alembic our
models to compare against.
"""

from logging.config import fileConfig
# What: sets up Python logging from a config file.
# Used for: applies the [loggers] section of alembic.ini.
# Why: so `alembic upgrade` prints each migration as it runs.

from alembic import context
# What: the running Alembic command's context: its settings and helpers.
# Used for: context.config (settings), context.configure() and run_migrations().
# Why: this is how env.py talks to Alembic.

from sqlalchemy import create_engine, pool
# What: SQLAlchemy's engine constructor, and its connection-pool options.
# Used for: connecting to the database to run migrations.
# Why: migrations use the same driver and URL format as the app.

from garage_ebay.config import get_settings
from garage_ebay.models import Base
# What: the app's settings, and the base class that knows every table.
# Used for: DATABASE_URL, and Base.metadata for autogenerate.
# Why: migrations hit the same database as the app, with no separate config.

config = context.config
# What: Alembic's settings: alembic.ini plus anything passed in from code.
# Used for: reading options, and config.attributes from the tests.
# Why: config.attributes lets tests pass values in without editing files.

if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)
# What: turns on Alembic's log output.
# Used for: lines like "Running upgrade -> 20499532a0c9, create items table".
# Why: skipped when tests set configure_logger=False, to keep test output clean.

target_metadata = Base.metadata
# What: the full list of our tables and columns.
# Used for: `alembic revision --autogenerate` compares it with the real database.
# Why: that comparison is how Alembic drafts a migration for us.


def database_url() -> str:
    # What: picks which database to migrate.
    # Used for: tests pass their own (garage_ebay_test); otherwise DATABASE_URL from .env.
    # Why: tests must never migrate your dev database by accident.
    # Syntax: `url if isinstance(url, str) else ...` -> use url if it's text, else the fallback.
    url = config.attributes.get("database_url")
    return url if isinstance(url, str) else get_settings().database_url


def run_migrations_offline() -> None:
    # What: "offline" mode: prints the SQL instead of running it.
    # Used for: `alembic upgrade head --sql` -> review the exact SQL before running it.
    # Why: useful for checking what a migration will do to a real (production) database.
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
    # What: "online" mode: connects and runs the migrations. The normal case.
    # Used for: `alembic upgrade head`, `alembic downgrade -1`, and the test setup.
    # Why: everything runs in one transaction; Postgres can undo table changes, so a
    #   failed migration leaves the database as it was, not half-changed.
    """Connect and run the migrations, all inside one transaction."""
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    # NullPool: open one connection and close it after; a pool is pointless for a one-off

    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
# What: chooses the mode.
# Used for: --sql on the command line -> offline; otherwise online.
# Why: Alembic decides the mode; this file only runs the matching function.
