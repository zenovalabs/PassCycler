#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)

cd "$REPO_ROOT"

if [ ! -f ".env.local" ]; then
  echo "Missing .env.local. Start from .env.local.example." >&2
  exit 1
fi

git pull --ff-only

docker compose \
  --env-file .env.local \
  -f docker-compose.yml \
  -f docker-compose.local.yml \
  up -d

docker compose \
  --env-file .env.local \
  -f docker-compose.yml \
  -f docker-compose.local.yml \
  ps

VAULT_TOKEN=$(docker compose \
  --env-file .env.local \
  -f docker-compose.yml \
  -f docker-compose.local.yml \
  exec -T vault sh -lc 'sed -n "s/^Initial Root Token: //p" /vault/file/bootstrap-init.txt' 2>/dev/null || true)

echo
echo "Vault UI: http://127.0.0.1:${VAULT_PUBLISHED_PORT:-8200}"
echo "Syslog viewer: http://127.0.0.1:${SYSLOG_VIEWER_PUBLISHED_PORT:-8228}"
if [ -n "$VAULT_TOKEN" ]; then
  echo "Bootstrap Vault root token: $VAULT_TOKEN"
else
  echo "Bootstrap Vault root token: unavailable"
fi
