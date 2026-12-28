from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from garage_ebay.config import get_settings
from garage_ebay.models import Base

config = context.config

if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

url = config.attributes.get("database_url") or get_settings().database_url

with create_engine(url, poolclass=pool.NullPool).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
