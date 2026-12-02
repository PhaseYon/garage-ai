# garage-ebay API

FastAPI back end: items, and later pricing, publishing and orders.

## Setup

Needs [uv](https://docs.astral.sh/uv/) and Docker. Run everything from `apps/api/` unless noted.

```bash
docker compose up -d db          # from the repo root: local Postgres (dev and tests only)
cp .env.example .env             # local settings; .env is git-ignored
uv sync                          # creates .venv and installs locked dependencies
uv run alembic upgrade head      # creates the tables
```

## Everyday commands

| Command | What it does |
| --- | --- |
| `uv run fastapi dev` | API at http://localhost:8000, reloads on save. Try it at `/docs` |
| `uv run pytest` | Tests, against a separate `garage_ebay_test` database |
| `uv run ruff check .` | Lint |
| `uv run ruff format .` | Format |
| `uv run mypy` | Type check (strict) |

## Database changes

1. Change the models in `src/garage_ebay/models.py`.
2. `uv run alembic revision --autogenerate -m "what changed"` drafts a migration.
3. Read the draft in `migrations/versions/` and fix anything it missed (renames, data changes).
4. `uv run alembic upgrade head` applies it. `uv run alembic downgrade -1` undoes the last one.

## Layout

```text
src/garage_ebay/
├── main.py            FastAPI app
├── config.py          settings from .env
├── db.py              database connection, one session per request
├── models.py          tables
├── schemas.py         request and response shapes
├── routes/            endpoints: check input, call a service, shape the response
└── services/          business rules
migrations/            Alembic migrations
tests/
```
