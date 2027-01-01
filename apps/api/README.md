# garage-ebay API

FastAPI back end: items, photos, research, pricing and exports. For how it fits together, see [ARCHITECTURE.md](../../ARCHITECTURE.md).

## Setup

Needs [uv](https://docs.astral.sh/uv/) and Docker. Run everything from `apps/api/` unless noted.

From the repo root, start the local Postgres (dev and tests only):

```bash
docker compose up -d db
```

Then, from `apps/api/`, create your git-ignored `.env`, install the locked dependencies and create the tables:

```bash
cp .env.example .env
uv sync
uv run alembic upgrade head
```

## Everyday commands

| Command | What it does |
| --- | --- |
| `uv run fastapi dev` | API at http://localhost:8000, reloads on save. Try it at `/docs` |
| `uv run python -m garage_ebay.worker` | Prices waiting boxes. Without it, they keep waiting |
| `pnpm dev` (in `apps/web`) | Web app at http://localhost:3000, reloads on save |
| `uv run pytest` | Tests, against a separate `garage_ebay_test` database |
| `uv run ruff check .` | Lint |
| `uv run ruff format .` | Format |
| `uv run mypy` | Type check (strict) |
| `uv run python -m evals` | Tests prices and listings with real Claude calls. **Costs money:** 13 calls. Stops at the first failure. Add `all` for every test (215 calls, and up to 120 web searches at 1 cent each), or part of a test's name for just that one |

## Database changes

1. Change the models in `src/garage_ebay/models.py`.
2. `uv run alembic revision --autogenerate -m "what changed"` drafts a migration.
3. Read the draft in `migrations/versions/` and fix anything it missed (renames, data changes).
4. `uv run alembic upgrade head` applies it. `uv run alembic downgrade -1` undoes the last one.
