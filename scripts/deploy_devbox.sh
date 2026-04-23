#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)

cd "$REPO_ROOT"

if [ ! -f ".env.devbox" ]; then
  echo "Missing .env.devbox. Start from .env.devbox.example." >&2
  exit 1
fi

git pull --ff-only

docker compose \
  --env-file .env.devbox \
  -f docker-compose.yml \
  -f docker-compose.devbox.yml \
  up -d

docker compose \
  --env-file .env.devbox \
  -f docker-compose.yml \
  -f docker-compose.devbox.yml \
  ps

VAULT_TOKEN=$(docker compose \
  --env-file .env.devbox \
  -f docker-compose.yml \
  -f docker-compose.devbox.yml \
  exec -T vault sh -lc 'sed -n "s/^Initial Root Token: //p" /vault/file/bootstrap-init.txt' 2>/dev/null || true)

echo
echo "Vault UI: http://10.10.20.50:${VAULT_PUBLISHED_PORT:-8200}"
echo "Syslog viewer: http://10.10.20.50:${SYSLOG_VIEWER_PUBLISHED_PORT:-8228}"
if [ -n "$VAULT_TOKEN" ]; then
  echo "Bootstrap Vault root token: $VAULT_TOKEN"
else
  echo "Bootstrap Vault root token: unavailable"
fi
