#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."

docker compose up -d --wait db
docker compose exec -T db createdb -U garage garage_ebay_demo 2>/dev/null || true
[ -f apps/api/.env ] || cp apps/api/.env.example apps/api/.env

export API_URL=http://127.0.0.1:3100/api DIST_DIR=build NEXT_PUBLIC_AUTH=local
(cd apps/web && pnpm install --frozen-lockfile && pnpm build)

trap 'kill 0' EXIT
(cd apps/web && pnpm exec next start --hostname 127.0.0.1 --port 3101) &
cd apps/api && uv run python ../demo/server.py
