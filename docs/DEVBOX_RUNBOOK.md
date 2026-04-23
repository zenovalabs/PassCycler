# DevBox Runbook

This runbook is the exact bootstrap and runtime procedure for the Cisco DevNet sandbox deployment on the `DevBox` at `10.10.20.50`.

## Scope

This runbook assumes:

- the PassCycler stack will run directly on `10.10.20.50`
- the managed demo devices are:
  - `10.10.20.48` `Catalyst 8000v`
  - `10.10.20.40` `Nexus 9k`

## Bootstrap Versus Runtime

Keep these phases separate:

- `bootstrap`: first configuration of the devices with the published sandbox credentials
- `runtime`: steady-state stack execution and later rotations with the break-glass credentials

Use these inventories accordingly:

- `bootstrap`: [ansible/inventory.devnet.bootstrap.yml](../ansible/inventory.devnet.bootstrap.yml)
- `runtime`: [ansible/inventory.devnet.yml](../ansible/inventory.devnet.yml)

## 1. Get The Repository Onto The DevBox

On the `DevBox`:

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

## 2. Prepare The Environment On The DevBox

Create the env file on the `DevBox` in the repository root:

```bash
cp .env.devbox.example .env.devbox
```

Review and fill in:

- `PASSCYCLER_INITIAL_IOSXE_PASSWORD`
- `PASSCYCLER_INITIAL_NXOS_PASSWORD`
- optional `VAULT_ADMIN_PASSWORD`
- optional `VAULT_OPERATOR_1_PASSWORD`
- optional `VAULT_OPERATOR_2_PASSWORD`

These values seed the initial Vault secrets. They do not replace the published static sandbox usernames already present on the devices.
They must also be treated as the authoritative initial break-glass passwords that the switch bootstrap step will configure on the devices.

The `.env.devbox` file must exist in the same repository root where you run the commands below. If you see `Couldn't find env file: /home/developer/.env.devbox`, you are outside the repository directory, or you did not create `.env.devbox` in that repository root yet.

## 3. Bootstrap The Devices

Run the DevBox bootstrap helper:

```bash
./scripts/bootstrap_devbox_switches.sh
```

This helper builds the orchestrator image if needed and runs the bootstrap playbooks from the orchestrator container with `iosxe` and `nxos` break-glass passwords derived from `.env.devbox`.
That keeps the device-side initial credentials aligned with what Vault seeds under `passcycler/groups/...`.
It runs without Compose dependencies, so a previously failed `vault-bootstrap` container does not block switch bootstrap retries.

After this step, treat [ansible/inventory.devnet.yml](../ansible/inventory.devnet.yml) as the runtime inventory for break-glass rotation.

The bootstrap playbooks are additive. They configure syslog, AAA fallback, and the PassCycler break-glass account, but they do not delete unrelated static local usernames such as the published sandbox bootstrap users.

## 4. Start The Runtime Stack

```bash
docker compose --env-file .env.devbox -f docker-compose.yml -f docker-compose.devbox.yml up -d
```

Easy path for later updates:

```bash
./scripts/deploy_devbox.sh
```

The helper does three things:

- runs `git pull --ff-only`
- starts or refreshes the DevBox stack with the DevBox compose variant
- prints `docker compose ps`
- prints the Vault UI URL, the syslog viewer URL, and the current bootstrap Vault root token

## 5. Verify Published Ports

Expected published ports on the `DevBox`:

- `5140/udp` for syslog
- `8200/tcp` for Vault UI and API
- `8228/tcp` for the syslog viewer UI

Verify:

```bash
docker compose ps
```

## 6. Access Vault From The Laptop

Direct over VPN:

```text
http://10.10.20.50:8200
```

Fallback through SSH port forwarding:

```bash
ssh -L 8200:127.0.0.1:8200 developer@10.10.20.50
```

Then open:

```text
http://127.0.0.1:8200
```

For the first Vault login, read the bootstrap root token:

```bash
docker compose exec -T vault sh -lc 'sed -n "s/^Initial Root Token: //p" /vault/file/bootstrap-init.txt'
```

`./scripts/deploy_devbox.sh` now prints this token automatically after a successful deploy.

To validate that token in one shell session:

```bash
docker compose exec -T vault sh -lc 'export VAULT_ADDR=http://127.0.0.1:8200; export VAULT_TOKEN=$(sed -n "s/^Initial Root Token: //p" /vault/file/bootstrap-init.txt); vault status && vault token lookup'
```

## 7. Watch Syslog On The DevBox Stack

```bash
docker compose exec -T syslog sh -lc 'mkdir -p /var/log/passcycler && touch /var/log/passcycler/network.log && tail -f /var/log/passcycler/network.log'
```

`network.log` is created only after the first received syslog message. Pre-creating it avoids a false failure on a fresh stack.

To watch the forwarded Vault audit feed inside the same syslog container:

```bash
docker compose exec -T syslog sh -lc 'mkdir -p /var/log/passcycler && touch /var/log/passcycler/vault.log && tail -f /var/log/passcycler/vault.log'
```

To use the browser viewer for both tailed streams, open:

```text
http://10.10.20.50:8228
```

## 8. Runtime Principle

Do not use the bootstrap inventory for rotations.

Steady-state operation on the `DevBox` should always use:

- [ansible/inventory.devnet.yml](../ansible/inventory.devnet.yml)
- [docker-compose.devbox.yml](../docker-compose.devbox.yml)
- [config/passcycler.devbox.yml](../config/passcycler.devbox.yml)
- [scripts/deploy_devbox.sh](../scripts/deploy_devbox.sh)
