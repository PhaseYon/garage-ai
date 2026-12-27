# garage-ebay

Scan a box, photograph it, get a suggested price, approve it, export one CSV for eBay Seller Hub. One user, runs locally.

## Rules

- **No comments or docstrings.** Names and small functions carry the meaning. The only exception is the Alembic migration header.
- **DRY and small.** The owner skims this code. Reuse what exists, add no layer, option or dependency without a present need, and delete what you replace.
- **Never automate eBay.** No scraping, bots or logged-in browser control. The app only produces a file that the owner uploads.
- **Claude judges, Python calculates.** The model finds comparable listings. Prices, discounts and fees are computed in `services/pricing.py`.
- **Nothing is exported without approval.** Show the owner's payout, but never warn about or block a low one.
- Secrets live in `apps/api/.env` and are never committed or printed.

## Layout

- `apps/api`: FastAPI, SQLAlchemy, Postgres. Routes handle HTTP, services hold the rules, `schemas.py` is the API contract.
- `apps/web`: Next.js. Calls the API through `/api/*`.
- `apps/demo`: test app with made-up boxes and its own database. Reset and other test tools go here, never in the real app.

## Checks

From `apps/api`: `uv run ruff check . ../demo && uv run ruff format --check . ../demo && uv run mypy && uv run mypy ../demo/server.py && uv run pytest`

From `apps/web`: `pnpm lint && pnpm typecheck && pnpm build`

After changing a screen, restart the test app, then from `apps/api`: `uv run --with playwright python ../demo/click_through.py`. It clicks through the whole app in about a minute and **deletes the test app's boxes**. The first time, run `uv run --with playwright playwright install firefox`.

Test behavior that could really break, not every line.
