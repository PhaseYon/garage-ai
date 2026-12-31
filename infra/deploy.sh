#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../apps/api"

if [ -z "${DEPLOYING:-}" ]; then
  with_settings=(uv run --env-file .env --env-file .env.production)
  if "${with_settings[@]}" true 2>&1 | grep "Failed to parse" >/dev/null; then
    echo "Put quotes around any value with a space in apps/api/.env and .env.production"
    exit 1
  fi
  DEPLOYING=1 exec "${with_settings[@]}" ../../infra/deploy.sh
fi

unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY
export AWS_PROFILE=garage AWS_REGION="${AWS_REGION:-us-east-2}" AWS_PAGER=""

: "${DATABASE_URL:?}" "${WEB_URL:?}" "${S3_BUCKET:?}" "${SHIPS_FROM:?}"
: "${CLERK_ISSUER:?}" "${OWNER_EMAIL:?}"
WEB_URL="${WEB_URL%/}"
settings=(S3_BUCKET WEB_URL SHIPS_FROM OWNER_EMAIL CLERK_ISSUER DATABASE_URL ANTHROPIC_API_KEY
  SOLDCOMPS_API_KEY COMPSAPI_API_KEY SENTRY_DSN OTEL_EXPORTER_OTLP_ENDPOINT
  OTEL_EXPORTER_OTLP_HEADERS)
case "$DATABASE_URL $WEB_URL" in
  *localhost*)
    echo "Set DATABASE_URL and WEB_URL to the live ones in apps/api/.env.production"
    exit 1
    ;;
esac

account=$(aws sts get-caller-identity --query Account --output text)
registry="$account.dkr.ecr.$AWS_REGION.amazonaws.com"
image="$registry/garage-ebay:$(date +%Y%m%d-%H%M%S)"

aws ecr describe-repositories --repository-names garage-ebay >/dev/null 2>&1 ||
  aws ecr create-repository --repository-name garage-ebay >/dev/null
aws ecr put-lifecycle-policy --repository-name garage-ebay --lifecycle-policy-text '{"rules":[{
  "rulePriority":1,"action":{"type":"expire"},
  "selection":{"tagStatus":"any","countType":"imageCountMoreThan","countNumber":2}}]}' >/dev/null

DOCKER_CONFIG=$(mktemp -d)
export DOCKER_CONFIG
trap 'rm -rf "$DOCKER_CONFIG"' EXIT
aws ecr get-login-password | docker login --username AWS --password-stdin "$registry"
docker build --platform linux/amd64 --provenance=false --tag "$image" .
docker push "$image"

uv run alembic upgrade head

parameters=("ImageUri=$image")
for name in "${settings[@]}"; do
  parameters+=("${name//_/}=${!name:-}")
done
aws cloudformation deploy --stack-name garage-ebay --template-file ../../infra/aws.yaml \
  --capabilities CAPABILITY_IAM CAPABILITY_AUTO_EXPAND --no-fail-on-empty-changeset \
  --parameter-overrides "${parameters[@]}"

echo "API_URL for Vercel:"
aws cloudformation describe-stacks --stack-name garage-ebay \
  --query "Stacks[0].Outputs[0].OutputValue" --output text
