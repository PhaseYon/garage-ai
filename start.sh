#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

docker compose up -d --wait db
[ -f apps/api/.env ] || cp apps/api/.env.example apps/api/.env
(cd apps/api && uv run alembic upgrade head)
(cd apps/web && pnpm install --frozen-lockfile && pnpm build)

trap 'kill 0' EXIT
(cd apps/api && uv run fastapi run --host 127.0.0.1) &
cd apps/web && pnpm start
