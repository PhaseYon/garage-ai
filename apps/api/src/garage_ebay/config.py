"""App settings, read from environment variables or apps/api/.env.

DEVELOPER NOTICE: the big-picture ideas behind this file
--------------------------------------------------------
Environment variables. Named values the operating system hands to a program, e.g.
DATABASE_URL=postgresql+psycopg://... The program reads them at startup, so the values
never need to be written into the code.

.env file. A local file listing those variables, so you don't set them by hand each
time. It's git-ignored because it can hold passwords and API keys (eBay, Claude, later).

Why settings live outside the code. The same code runs on your laptop (Docker database),
in tests (test database) and in production (Supabase); only the settings differ. So
switching never means editing code, and secrets never reach GitHub.
"""

from functools import lru_cache
# What: a decorator that remembers a function's result after the first call.
# Used for: get_settings() reads .env once; later calls return the same Settings.
# Why: reading the file on every request would be slow.

from pydantic_settings import BaseSettings, SettingsConfigDict
# What: Pydantic's settings classes.
# Used for: Settings below fills its fields from environment variables and .env.
# Why: a missing or badly typed setting fails at startup with a clear message,
#   instead of crashing later in the middle of a request.


class Settings(BaseSettings):
    # What: all the app's settings in one typed object.
    # Used for: get_settings().database_url, e.g. in db.py.
    # Why: one place lists every setting the app needs.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    # What: where settings come from.
    # Used for: reads .env from the folder the app runs in (apps/api/).
    # Why: extra="ignore", so unrelated lines in .env don't cause errors.

    database_url: str
    # What: the database's address and login.
    # Used for: filled from the DATABASE_URL variable (names match ignoring case).
    # Why: required (no default), so startup fails clearly if it's missing.
    # Syntax: postgresql+psycopg://garage:garage@localhost:5432/garage_ebay
    #   -> driver://user:password@host:port/database_name


@lru_cache
def get_settings() -> Settings:
    # What: returns the app's settings.
    # Used for: anywhere code needs a setting.
    # Why: a function (not a module-level variable), so importing the app never needs a .env;
    #   settings load only when first used.
    """Load settings once, on first use, so importing the app never needs a .env."""
    return Settings()
