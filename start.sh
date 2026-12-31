#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

docker compose up -d --wait db
[ -f apps/api/.env ] || cp apps/api/.env.example apps/api/.env

case "${1:-site}" in
  live)
    docker compose exec -T db createdb -U garage garage_ebay_live 2>/dev/null || true
    export DATABASE_URL=postgresql+psycopg://garage:garage@localhost:5432/garage_ebay_live
    export PHOTO_DIR=data/live-photos AUTH=local NEXT_PUBLIC_AUTH=local
    ;;
  site)
    if ! grep -qs '^NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_' apps/web/.env.local; then
      echo "Add your Clerk key to apps/web/.env.local first (see README), or run ./start.sh live"
      exit 1
    fi
    ;;
  *)
    echo "Use ./start.sh or ./start.sh live"
    exit 1
    ;;
esac

(cd apps/api && uv run alembic upgrade head)
(cd apps/web && pnpm install --frozen-lockfile && pnpm build)

trap 'kill 0' EXIT
(cd apps/api && uv run fastapi run --host 127.0.0.1) &
(cd apps/api && uv run python -m garage_ebay.worker) &
cd apps/web && pnpm start
