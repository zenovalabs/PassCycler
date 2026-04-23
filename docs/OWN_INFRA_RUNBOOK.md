# Own Infrastructure Runbook

This runbook is the exact bootstrap and runtime procedure for the `own infrastructure` deployment variant.

## Scope

This runbook assumes:

- the PassCycler stack will run on the local Docker host or on a local server
- managed devices have direct bidirectional network reachability to that Docker host
- managed devices can send syslog directly to the Docker host IP
- the orchestrator host can reach managed devices directly over SSH

## Bootstrap Versus Runtime

Keep these phases separate:

- `bootstrap`: first configuration of devices with their current administrative SSH credentials
- `runtime`: steady-state stack execution and later rotations with the break-glass credentials

Recommended inventory usage:

- `bootstrap`: create a local bootstrap inventory derived from [ansible/inventory.local.example.yml](../ansible/inventory.local.example.yml)
- `runtime`: use a steady-state inventory derived from the same template, but updated to the current break-glass credentials after baseline rollout

## 1. Prepare The Repository

On the host that will run Docker:

```bash
git clone <YOUR_REPO_URL> PassCycler
cd PassCycler
git pull
```

If the repository is already present:

```bash
cd PassCycler
git pull
```

## 2. Prepare The Environment

Create the local env file:

```bash
cp .env.local.example .env.local
```

Review and fill in:

- `PASSCYCLER_INITIAL_PASSWORD` or per-platform initial passwords
- optional `VAULT_ADMIN_PASSWORD`
- optional `VAULT_OPERATOR_1_PASSWORD`
- optional `VAULT_OPERATOR_2_PASSWORD`

## 3. Prepare The Inventory

Start from:

- [ansible/inventory.local.example.yml](../ansible/inventory.local.example.yml)

Set at minimum:

- device management IP addresses
- bootstrap SSH usernames and passwords
- break-glass usernames and passwords
- `syslog_host` to the IP address of the Docker host
- TACACS+ test values if you want AAA fallback validation

## 4. Bootstrap The Devices

Install local Python and Ansible dependencies if needed:

```bash
python3 -m venv .venv
./.venv/bin/pip install -e .[dev]
./.venv/bin/pip install paramiko
```

Run the bootstrap playbook against your local inventory:

```bash
ANSIBLE_LOCAL_TEMP=$PWD/.ansible/tmp \
ANSIBLE_HOME=$PWD/.ansible \
ANSIBLE_HOST_KEY_CHECKING=False \
./.venv/bin/ansible-playbook -i ansible/inventory.local.yml ansible/playbooks/bootstrap_demo_lab.yml
```

After this step, update your steady-state inventory so it reflects the break-glass credentials that should be used for runtime rotation.

## 5. Start The Runtime Stack

On the Docker host, start the local-infrastructure variant:

```bash
docker compose --env-file .env.local -f docker-compose.yml -f docker-compose.local.yml up -d
```

Easy path for later updates:

```bash
./scripts/deploy_local.sh
```

The helper does three things:

- runs `git pull --ff-only`
- starts or refreshes the local stack with the local compose variant
- prints `docker compose ps`
- prints the Vault UI URL, the syslog viewer URL, and the current bootstrap Vault root token

For the first Vault login, you can also read the bootstrap root token directly:

```bash
docker compose --env-file .env.local -f docker-compose.yml -f docker-compose.local.yml exec -T vault sh -lc 'sed -n "s/^Initial Root Token: //p" /vault/file/bootstrap-init.txt'
```

If the stack runs on the same machine as your browser:

```text
DOCKER_HOST_IP = 'localhost' or '127.0.0.1'
```

If the stack runs on another Docker host, open:

```text
http://DOCKER_HOST_IP:8200
```

## 6. Verify Published Ports

Expected published ports on the Docker host:

- `5140/udp` for syslog
- `8200/tcp` for Vault UI and API
- `8228/tcp` for the syslog viewer UI

Verify:

```bash
docker compose ps
```

## 7. Verify Direct Reachability

Before expecting live syslog and rotation to work, confirm:

- devices can reach `DOCKER_HOST_IP:5140/udp`
- the orchestrator host can SSH to device management IPs
- operators can reach `http://DOCKER_HOST_IP:8200` for Vault UI and API access
- operators can reach `http://DOCKER_HOST_IP:8228` for the syslog viewer UI

`DOCKER_HOST_IP` must be the actual IP address of the host that published the local stack ports. It must be routable from:

- managed devices for `5140/udp`
- the operator workstation or browser for `8200/tcp`
- the operator workstation or browser for `8228/tcp`

Quick checks from the operator workstation:

```bash
curl -I http://DOCKER_HOST_IP:8200
curl -I http://DOCKER_HOST_IP:8228
```

## 8. Watch Syslog On The Local Stack

```bash
docker compose exec -T syslog sh -lc 'mkdir -p /var/log/passcycler && touch /var/log/passcycler/network.log && tail -f /var/log/passcycler/network.log'
```

To watch the forwarded Vault audit stream:

```bash
docker compose exec -T syslog sh -lc 'mkdir -p /var/log/passcycler && touch /var/log/passcycler/vault.log && tail -f /var/log/passcycler/vault.log'
```

To use the browser viewer, open:

```text
http://DOCKER_HOST_IP:8228
```

## 9. Runtime Principle

Do not keep using stale bootstrap credentials for rotations.

Steady-state operation in this variant should always use:

- a current local runtime inventory derived from [ansible/inventory.local.example.yml](../ansible/inventory.local.example.yml)
- [docker-compose.local.yml](../docker-compose.local.yml)
- [config/passcycler.local.yml](../config/passcycler.local.yml)
- [scripts/deploy_local.sh](../scripts/deploy_local.sh)
