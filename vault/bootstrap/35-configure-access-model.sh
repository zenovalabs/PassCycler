#!/usr/bin/env sh
set -eu

: "${VAULT_ADDR:=http://vault:8200}"

export VAULT_ADDR

vault write sys/policies/password/passcycler-breakglass policy=@/vault/bootstrap/20-password-policy.hcl >/dev/null

vault policy write passcycler-admin /vault/bootstrap/30-admin-policy.hcl >/dev/null
vault policy write passcycler-bootstrap-reader /vault/bootstrap/31-bootstrap-reader-policy.hcl >/dev/null
vault policy write passcycler-password-cycler /vault/bootstrap/32-password-cycler-policy.hcl >/dev/null
vault policy write passcycler-operator-device-1 /vault/bootstrap/33-operator-switch-1-policy.hcl >/dev/null
vault policy write passcycler-operator-device-2 /vault/bootstrap/34-operator-switch-2-policy.hcl >/dev/null

if ! vault auth list -format=json | grep -q '"approle/"'; then
  vault auth enable approle >/dev/null
fi

vault write auth/approle/role/passcycler-bootstrap-reader \
  token_policies="passcycler-bootstrap-reader" \
  token_ttl="1h" \
  token_max_ttl="4h" >/dev/null

vault write auth/approle/role/passcycler-password-cycler \
  token_policies="passcycler-password-cycler" \
  token_ttl="1h" \
  token_max_ttl="24h" >/dev/null

mkdir -p /vault/file/auth

vault read -field=role_id auth/approle/role/passcycler-bootstrap-reader/role-id \
  > /vault/file/auth/passcycler-bootstrap-reader.role_id
vault write -f -field=secret_id auth/approle/role/passcycler-bootstrap-reader/secret-id \
  > /vault/file/auth/passcycler-bootstrap-reader.secret_id

vault read -field=role_id auth/approle/role/passcycler-password-cycler/role-id \
  > /vault/file/auth/passcycler-password-cycler.role_id
vault write -f -field=secret_id auth/approle/role/passcycler-password-cycler/secret-id \
  > /vault/file/auth/passcycler-password-cycler.secret_id

if [ -n "${VAULT_ADMIN_PASSWORD:-}" ] || [ -n "${VAULT_OPERATOR_1_PASSWORD:-}" ] || [ -n "${VAULT_OPERATOR_2_PASSWORD:-}" ]; then
  if ! vault auth list -format=json | grep -q '"userpass/"'; then
    vault auth enable userpass >/dev/null
  fi
fi

if [ -n "${VAULT_ADMIN_PASSWORD:-}" ]; then
  vault write auth/userpass/users/passcycler-admin \
    password="${VAULT_ADMIN_PASSWORD}" \
    token_policies="passcycler-admin" >/dev/null
fi

if [ -n "${VAULT_OPERATOR_1_PASSWORD:-}" ]; then
  vault write auth/userpass/users/operator1 \
    password="${VAULT_OPERATOR_1_PASSWORD}" \
    token_policies="passcycler-operator-device-1" >/dev/null
fi

if [ -n "${VAULT_OPERATOR_2_PASSWORD:-}" ]; then
  vault write auth/userpass/users/operator2 \
    password="${VAULT_OPERATOR_2_PASSWORD}" \
    token_policies="passcycler-operator-device-2" >/dev/null
fi
