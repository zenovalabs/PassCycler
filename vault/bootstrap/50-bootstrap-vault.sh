#!/usr/bin/env sh
set -eu

: "${VAULT_ADDR:=http://vault:8200}"
INIT_FILE="/vault/file/bootstrap-init.txt"

export VAULT_ADDR

if [ -f "$INIT_FILE" ]; then
  ROOT_TOKEN="$(sed -n 's/^Initial Root Token: //p' "$INIT_FILE")"
  if [ -n "$ROOT_TOKEN" ]; then
    export VAULT_TOKEN="$ROOT_TOKEN"
  fi
fi

/bin/sh /vault/bootstrap/10-enable-kv.sh
/bin/sh /vault/bootstrap/15-enable-audit.sh

/bin/sh /vault/bootstrap/35-configure-access-model.sh
/bin/sh /vault/bootstrap/40-seed-groups.sh
