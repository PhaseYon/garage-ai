"""App settings, read from environment variables or apps/api/.env.

Secrets and per-machine values (database address, later API keys) live outside the
code, so the same code runs on your laptop, in tests and in production.
"""

# What: a decorator that remembers a function's result after the first call.
# Used for: get_settings() reads .env once; later calls return the same Settings.
# Why: reading the file on every request would be slow.
from functools import lru_cache

# What: Pydantic's settings classes.
# Used for: Settings below fills its fields from environment variables and .env.
# Why: a missing or badly typed setting fails at startup with a clear message,
#   instead of crashing later in the middle of a request.
from pydantic_settings import BaseSettings, SettingsConfigDict


# What: all the app's settings in one typed object.
# Used for: get_settings().database_url, e.g. in db.py.
# Why: one place lists every setting the app needs.
class Settings(BaseSettings):
    # What: where settings come from.
    # Used for: reads .env from the folder the app runs in (apps/api/).
    # Why: extra="ignore", so unrelated lines in .env don't cause errors.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # What: the database's address and login.
    # Used for: filled from the DATABASE_URL variable (names match ignoring case).
    # Why: required (no default), so startup fails clearly if it's missing.
    # Syntax: postgresql+psycopg://garage:garage@localhost:5432/garage_ebay
    #   -> driver://user:password@host:port/database_name
    database_url: str


# What: returns the app's settings.
# Used for: anywhere code needs a setting.
# Why: a function (not a module-level variable), so importing the app never needs a .env;
#   settings load only when first used.
@lru_cache
def get_settings() -> Settings:
    """Load settings once, on first use, so importing the app never needs a .env."""
    return Settings()
