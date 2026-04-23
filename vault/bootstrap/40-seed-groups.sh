#!/usr/bin/env sh
set -eu

: "${VAULT_ADDR:=http://vault:8200}"

export VAULT_ADDR

initial_password="${PASSCYCLER_INITIAL_PASSWORD:-change-me}"
iosxe_initial_password="${PASSCYCLER_INITIAL_IOSXE_PASSWORD:-$initial_password}"
nxos_initial_password="${PASSCYCLER_INITIAL_NXOS_PASSWORD:-$initial_password}"

vault kv put passcycler/groups/iosxe/devnet-cat8kv \
  group_name="iosxe/devnet-cat8kv" \
  device_type="iosxe" \
  site="devnet-cat8kv" \
  username="breakglass_iosxe" \
  password="${iosxe_initial_password}" \
  password_policy="passcycler-breakglass" \
  rotation_version="1" \
  rotated_at="2026-04-20T00:00:00Z" \
  devices='["devnet-cat8kv"]'

vault kv put passcycler/bootstrap/users/breakglass_iosxe \
  username="breakglass_iosxe" \
  initial_password="${iosxe_initial_password}" \
  current_password="${iosxe_initial_password}" \
  canonical_group="iosxe/devnet-cat8kv" \
  groups='["iosxe/devnet-cat8kv"]' \
  devices='["devnet-cat8kv"]'

vault kv put passcycler/users/breakglass_iosxe \
  username="breakglass_iosxe" \
  current_password="${iosxe_initial_password}" \
  canonical_group="iosxe/devnet-cat8kv" \
  groups='["iosxe/devnet-cat8kv"]' \
  devices='["devnet-cat8kv"]'

vault kv put passcycler/devices/devnet-cat8kv \
  hostname="devnet-cat8kv" \
  group_name="iosxe/devnet-cat8kv" \
  username="breakglass_iosxe" \
  password="${iosxe_initial_password}" \
  vault_path="passcycler/groups/iosxe/devnet-cat8kv"

vault kv put passcycler/groups/nxos/devnet-n9k \
  group_name="nxos/devnet-n9k" \
  device_type="nxos" \
  site="devnet-n9k" \
  username="breakglass_nxos" \
  password="${nxos_initial_password}" \
  password_policy="passcycler-breakglass" \
  rotation_version="1" \
  rotated_at="2026-04-20T00:00:00Z" \
  devices='["devnet-n9k"]'

vault kv put passcycler/bootstrap/users/breakglass_nxos \
  username="breakglass_nxos" \
  initial_password="${nxos_initial_password}" \
  current_password="${nxos_initial_password}" \
  canonical_group="nxos/devnet-n9k" \
  groups='["nxos/devnet-n9k"]' \
  devices='["devnet-n9k"]'

vault kv put passcycler/users/breakglass_nxos \
  username="breakglass_nxos" \
  current_password="${nxos_initial_password}" \
  canonical_group="nxos/devnet-n9k" \
  groups='["nxos/devnet-n9k"]' \
  devices='["devnet-n9k"]'

vault kv put passcycler/devices/devnet-n9k \
  hostname="devnet-n9k" \
  group_name="nxos/devnet-n9k" \
  username="breakglass_nxos" \
  password="${nxos_initial_password}" \
  vault_path="passcycler/groups/nxos/devnet-n9k"
