#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)

cd "$REPO_ROOT"

if [ ! -f ".env.devbox" ]; then
  echo "Missing .env.devbox. Start from .env.devbox.example." >&2
  exit 1
fi

if [ ! -f "ansible/inventory.devnet.bootstrap.yml" ]; then
  echo "Missing ansible/inventory.devnet.bootstrap.yml." >&2
  exit 1
fi

docker compose \
  --env-file .env.devbox \
  -f docker-compose.yml \
  -f docker-compose.devbox.yml \
  build orchestrator

docker compose \
  --env-file .env.devbox \
  -f docker-compose.yml \
  -f docker-compose.devbox.yml \
  run --rm --no-deps --entrypoint sh orchestrator -lc '
    set -eu
    initial_password="${PASSCYCLER_INITIAL_PASSWORD:-change-me}"
    iosxe_initial_password="${PASSCYCLER_INITIAL_IOSXE_PASSWORD:-$initial_password}"
    nxos_initial_password="${PASSCYCLER_INITIAL_NXOS_PASSWORD:-$initial_password}"
    ansible-playbook \
      -i /workspace/ansible/inventory.devnet.bootstrap.yml \
      /workspace/ansible/playbooks/bootstrap_demo_lab.yml \
      -e "iosxe_breakglass_password=${iosxe_initial_password}" \
      -e "nxos_breakglass_password=${nxos_initial_password}"
  '
