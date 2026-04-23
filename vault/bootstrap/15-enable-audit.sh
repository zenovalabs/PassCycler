#!/usr/bin/env sh
set -eu

: "${VAULT_ADDR:=http://vault:8200}"

export VAULT_ADDR

if ! vault audit list -format=json | grep -q '"file/"'; then
  vault audit enable file file_path=/vault/logs/audit.log >/dev/null
fi
