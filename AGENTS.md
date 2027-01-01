# garage-ebay

Photograph a box's label, get a price and a listing, export one CSV for eBay Seller Hub. Every garage is private, and its owners invite people. There are no sign-ups yet: only the app's owner starts garages. Runs on one computer, or on Vercel, AWS Lambda and Neon.

## Rules

- **No comments or docstrings.** Names and small functions carry the meaning. The only exception is the Alembic migration header.
- **DRY and small.** The owner skims this code. Reuse what exists, add no layer, option or dependency without a present need, and delete what you replace.
- **Never automate eBay.** No scraping, bots or logged-in browser control. The app only produces a file that the owner uploads.
- **Claude judges, Python calculates.** Haiku reads the label, writes the listing and fills in eBay's fields for its category, marks bad matches by row number and decides the market price. Sonnet is only the judge in the evals. Python counts sales and works out discounts and fees in `services/pricing.py`.
- **Respect every site's limits.** Outside lookups go through `services/sites.py`, and "too many requests" never means "not found".
- **The owner is in charge.** Any item can be edited until it's exported, and only an owner of the garage exports. With an S3 bucket set, exports are scheduled to go live 24 hours later, so they can delete a bad one first. Without one, the file only makes drafts. Show their payout, but never warn about or block a low one.
- **Labels stay private.** In S3, only `photos/` is public, and only cleaned photos of closed boxes go there.
- **The API decides who can do what.** Every router goes through `check_access`. Never rely on the web app hiding a button.
- **A garage never sees another garage's boxes.** Load boxes and exports through `routes/find.py`, which answers 404 for anyone else's.
- **Only the owner deploys.** Never create, change or delete anything on AWS, Neon or Vercel without their yes.
- Secrets live in `apps/api/.env` and `apps/api/.env.production` and are never committed or printed.

## Layout

- `apps/api`: FastAPI, SQLAlchemy, Postgres. Routes handle HTTP, services hold the rules, `schemas.py` is the API contract.
- `apps/web`: Next.js. Calls the API through `/api/*`.
- `apps/demo`: test app with made-up boxes and its own database. Reset and other test tools go here, never in the real app.
- `infra`: `aws.yaml` lists everything on AWS, and `deploy.sh` puts it there.

## Checks

From `apps/api`: `uv run ruff check . ../demo && uv run ruff format --check . ../demo && uv run mypy && uv run mypy ../demo/server.py && uv run pytest`

From `apps/web`: `pnpm lint && pnpm typecheck && NEXT_PUBLIC_AUTH=local pnpm build`

GitHub runs these same checks on every push, in `.github/workflows/ci.yml`. If you change a command here, change it there too.

After changing `infra/aws.yaml`: `uvx cfn-lint infra/aws.yaml`

After changing a screen, restart the test app, then from `apps/api`: `uv run --with playwright python ../demo/click_through.py`. It clicks through the whole app in about two minutes and **deletes the test app's boxes**. The first time, run `uv run --with playwright playwright install firefox`. After changing Home or the homepage's demo, run `../demo/take_pictures.py` the same way: it retakes the homepage's two pictures of Home and the picture that shared links show, and **refills the test app**.

`uv run python -m evals` tests the labels, prices and listings with real Claude calls. **It costs money, so only the owner runs it.**

Test behavior that could really break, not every line.
