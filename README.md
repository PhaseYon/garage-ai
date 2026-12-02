# garage-ebay

A web app that turns a boxed item into an eBay listing: scan the barcode, snap a photo, review the proposed price, approve.

**Stack:** Next.js, FastAPI, Celery + Redis, Postgres, Cloudflare R2.

## Repo layout

- `apps/api/`: FastAPI back end. Setup and commands in [its README](apps/api/README.md).
- `docker-compose.yml`: local Postgres for development and tests.

Status: step 1 done (scan a barcode, save an item). No eBay, web app or background jobs yet.
