# garage-ebay

Photograph a box's label, get a price and a listing, export one CSV for eBay Seller Hub. One shared garage: the owner is the admin and invites people. Runs locally.

## Rules

- **No comments or docstrings.** Names and small functions carry the meaning. The only exception is the Alembic migration header.
- **DRY and small.** The owner skims this code. Reuse what exists, add no layer, option or dependency without a present need, and delete what you replace.
- **Never automate eBay.** No scraping, bots or logged-in browser control. The app only produces a file that the owner uploads.
- **Claude judges, Python calculates.** Haiku reads the label, writes the listing with its brand and type, marks bad matches by row number and decides the market price. Sonnet is only the judge in the evals. Python counts sales and works out discounts and fees in `services/pricing.py`.
- **Respect every site's limits.** Outside lookups go through `services/sites.py`, and "too many requests" never means "not found".
- **The owner is in charge.** Any item can be edited until it's exported, and only the owner exports. With an S3 bucket set, exports are scheduled to go live 24 hours later, so they can delete a bad one first. Without one, the file only makes drafts. Show their payout, but never warn about or block a low one.
- **The API decides who can do what.** Every router goes through `check_access`. Never rely on the web app hiding a button.
- Secrets live in `apps/api/.env` and are never committed or printed.

## Layout

- `apps/api`: FastAPI, SQLAlchemy, Postgres. Routes handle HTTP, services hold the rules, `schemas.py` is the API contract.
- `apps/web`: Next.js. Calls the API through `/api/*`.
- `apps/demo`: test app with made-up boxes and its own database. Reset and other test tools go here, never in the real app.

## Checks

From `apps/api`: `uv run ruff check . ../demo && uv run ruff format --check . ../demo && uv run mypy && uv run mypy ../demo/server.py && uv run pytest`

From `apps/web`: `pnpm lint && pnpm typecheck && NEXT_PUBLIC_AUTH=local pnpm build`

GitHub runs these same checks on every push, in `.github/workflows/ci.yml`. If you change a command here, change it there too.

After changing a screen, restart the test app, then from `apps/api`: `uv run --with playwright python ../demo/click_through.py`. It clicks through the whole app in about a minute and **deletes the test app's boxes**. The first time, run `uv run --with playwright playwright install firefox`.

`uv run python -m evals` tests the labels, prices and listings with real Claude calls. **It costs money, so only the owner runs it.**

Test behavior that could really break, not every line.
