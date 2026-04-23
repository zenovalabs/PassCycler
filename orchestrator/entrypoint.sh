#!/usr/bin/env sh
set -eu

: "${INCIDENT_DB_PATH:=${PASSCYCLER_DB_PATH:-/var/lib/passcycler/state.sqlite}}"
: "${SYSLOG_PATH:=${PASSCYCLER_SYSLOG_PATH:-/var/log/passcycler/iosxe.log}}"
: "${VAULT_AUDIT_LOG_PATH:=/vault/logs/audit.log}"
: "${PYTHONPATH:=/workspace/src}"

export PYTHONPATH

mkdir -p "$(dirname "$INCIDENT_DB_PATH")"
touch "$INCIDENT_DB_PATH"

exec python -m passcycler.main
