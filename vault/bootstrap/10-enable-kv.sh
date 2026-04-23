#!/usr/bin/env sh
set -eu

: "${VAULT_ADDR:=http://vault:8200}"
INIT_FILE="/vault/file/bootstrap-init.txt"

while true; do
  if vault status >/tmp/vault-status.txt 2>&1; then
    break
  fi

  if grep -qi 'connection refused' /tmp/vault-status.txt; then
    sleep 1
    continue
  fi

  break
done

if grep -q 'Initialized[[:space:]]*false' /tmp/vault-status.txt; then
  vault operator init -key-shares=1 -key-threshold=1 > "$INIT_FILE"
  UNSEAL_KEY="$(sed -n 's/^Unseal Key 1: //p' "$INIT_FILE")"
  ROOT_TOKEN="$(sed -n 's/^Initial Root Token: //p' "$INIT_FILE")"
  export VAULT_TOKEN="$ROOT_TOKEN"
  vault operator unseal "$UNSEAL_KEY"
fi

if grep -q 'Sealed[[:space:]]*true' /tmp/vault-status.txt; then
  UNSEAL_KEY="$(sed -n 's/^Unseal Key 1: //p' "$INIT_FILE")"
  vault operator unseal "$UNSEAL_KEY"
fi

if ! vault secrets list -format=json | grep -q '"passcycler/"'; then
  vault secrets enable -path=passcycler kv-v2
fi
