# Operations

Operationally, PassCycler is expected to run with Vault, syslog, and the orchestrator in a controlled Docker Compose environment.

The runtime stack also includes a lightweight browser log viewer on port `8228`.

## Runbook Notes

- Keep non-sandbox secrets out of the repository. Published Cisco DevNet sandbox usernames and passwords may live in tracked files.
- Use the documented environment variables in `.env.example`.
- Treat break-glass rotation as an incident response workflow, not a routine maintenance task.
- Distinguish clearly between the `DevNet sandbox` variant and the `own infrastructure` variant when operating the stack.

## Expected Bootstrap Order

1. Prepare the Cisco DevNet sandbox reservation and connectivity.
2. Confirm SSH reachability to the IOS XE and NX-OS devices from the host.
3. Use [ansible/inventory.devnet.bootstrap.yml](ansible/inventory.devnet.bootstrap.yml) for the first device bootstrap, then switch to [ansible/inventory.devnet.yml](ansible/inventory.devnet.yml) for steady-state rotation and runtime validation.
4. Bootstrap Vault and seed initial group secrets.
5. Bootstrap the IOS XE and NX-OS devices with the Ansible baseline.
6. Start the runtime stack and verify Vault audit plus syslog ingestion.

Variant-specific compose startup:

- `DevNet sandbox / DevBox`: `docker compose --env-file .env.devbox.example -f docker-compose.yml -f docker-compose.devbox.yml up -d`
- `Own infrastructure`: `docker compose --env-file .env.local.example -f docker-compose.yml -f docker-compose.local.yml up -d`

Easy DevBox update path after the repository is already present on `10.10.20.50`:

- `./scripts/deploy_devbox.sh`

Easy own-infrastructure update path on the local Docker host:

- `./scripts/deploy_local.sh`

Both helper scripts also print the current bootstrap Vault root token after the stack is up.

## DevNet Sandbox Notes

The public release includes DevNet sandbox inventory templates in [ansible/inventory.devnet.yml](ansible/inventory.devnet.yml):

- reserve the sandbox at [devnetsandbox.cisco.com](https://devnetsandbox.cisco.com/)
- Cisco DevNet login supports GitHub, Cisco ID, Google, and Webex accounts
- use the specific sandbox [IOS XE on Cat8kv](https://devnetsandbox.cisco.com/DevNet/catalog/IOS%20XE%20on%20Cat8kv_ios-xe-cat-8kv)
- connect through `Cisco Secure Client 5` or `OpenConnect`
- demo hosts are `10.10.20.48` (`devnet-cat8kv`, IOS XE) and `10.10.20.40` (`devnet-n9k`, NX-OS)
- sandbox `DevBox` relay host is `10.10.20.50`
- populate [ansible/inventory.devnet.bootstrap.yml](ansible/inventory.devnet.bootstrap.yml) with the bootstrap credentials from your current reservation
- populate [ansible/inventory.devnet.yml](ansible/inventory.devnet.yml) with the current break-glass runtime credentials used by the orchestrator

The committed DevNet inventories in this public release contain placeholders only. Keep real credentials and tokens in local-only working copies.
The current DevBox-oriented sandbox deployment model in this repository was prepared specifically for the `IOS XE on Cat8kv` reservation shape.

## Recommended Sandbox Runtime Location

For the Cisco DevNet sandbox, the recommended runtime location is the sandbox `DevBox` at `10.10.20.50`, not the operator laptop.

Reason:

- the devices can route to `10.10.20.50`
- the reverse path to the VPN client IP on the laptop is not reliable
- Docker port publishing on the laptop cannot fix missing reverse routing from the sandbox devices

See [docs/DEVBOX_DEPLOYMENT.md](docs/DEVBOX_DEPLOYMENT.md) for the concrete port and access model.
Use [docs/DEVBOX_RUNBOOK.md](docs/DEVBOX_RUNBOOK.md) for the exact command sequence.

## Own Infrastructure Runtime Location

For a user-controlled infrastructure, the recommended runtime location is the local Docker host or a local server with direct network reachability to managed devices.

Requirements:

- devices must reach the Docker host IP directly
- the Docker host must reach devices directly over SSH
- syslog must target the published Docker host IP and port, not a container-only address

See [docs/DEPLOYMENT_VARIANTS.md](docs/DEPLOYMENT_VARIANTS.md) for the deployment split.
For inventory scaffolding in this variant, start from [ansible/inventory.local.example.yml](ansible/inventory.local.example.yml).
Use [docs/OWN_INFRA_RUNBOOK.md](docs/OWN_INFRA_RUNBOOK.md) for the exact command sequence.

## View Syslog From The Container

To watch the syslog file consumed by the orchestrator:

```bash
docker compose exec -T syslog sh -lc 'mkdir -p /var/log/passcycler && touch /var/log/passcycler/network.log && tail -f /var/log/passcycler/network.log'
```

`network.log` is created only after the first received syslog packet, so pre-creating it avoids a misleading `tail` failure on a fresh stack.

To inspect the most recent lines once without following:

```bash
docker compose exec -T syslog sh -lc 'tail -n 100 /var/log/passcycler/network.log'
```

To watch the Vault audit stream after it has been forwarded into the syslog container:

```bash
docker compose exec -T syslog sh -lc 'mkdir -p /var/log/passcycler && touch /var/log/passcycler/vault.log && tail -f /var/log/passcycler/vault.log'
```

To open the lightweight browser viewer for the tailed syslog streams:

```text
http://<docker-host>:8228
```

If the local `syslog` container is healthy but no device lines arrive, the current DevNet VPN path may not provide a return route from the sandbox devices back to the local VPN client. In that case, either move the stack to the `DevBox` or use the local DevBox relay path only for debugging.

### DevNet Syslog Path Debug

The current Cisco DevNet sandbox behaves like this:

- direct `device -> local Docker host` syslog to the VPN client IP is not reliable for this lab,
- the devices can reach the sandbox `DevBox` on `10.10.20.50:5140/udp`,
- the local `syslog` container itself is healthy and consumes UDP correctly,
- the practical demo path is therefore `device -> DevBox relay -> local syslog container`.

To bridge one real device-generated syslog message from the `DevBox` relay into the local container, run:

```bash
./.venv/bin/python scripts/devnet_syslog_relay.py
```

The helper listens on the sandbox `DevBox` for one UDP syslog packet and replays the exact payload into `127.0.0.1:5140`, which is already published by the local Docker `syslog` service.

This helper is a fallback diagnostic tool. It is not the preferred end-state deployment model for the sandbox.

## Vault Login And Token Access

To read the bootstrap root token from the running Vault volume:

```bash
docker compose exec -T vault sh -lc 'sed -n "s/^Initial Root Token: //p" /vault/file/bootstrap-init.txt'
```

This is the first-login token for the Vault UI or CLI immediately after bootstrap.

To log in with that token for one shell session:

```bash
docker compose exec -T vault sh -lc 'export VAULT_ADDR=http://127.0.0.1:8200; export VAULT_TOKEN=$(sed -n "s/^Initial Root Token: //p" /vault/file/bootstrap-init.txt); vault status && vault token lookup'
```

To inspect the orchestrator AppRole credentials:

```bash
docker compose exec -T vault sh -lc 'ls -l /vault/file/auth && echo "---" && cat /vault/file/auth/passcycler-password-cycler.role_id && echo && cat /vault/file/auth/passcycler-password-cycler.secret_id'
```

To authenticate through the Vault HTTP API with AppRole:

```bash
curl -s \
  --request POST \
  --data "{\"role_id\":\"$(docker compose exec -T vault sh -lc 'cat /vault/file/auth/passcycler-password-cycler.role_id')\",\"secret_id\":\"$(docker compose exec -T vault sh -lc 'cat /vault/file/auth/passcycler-password-cycler.secret_id')\"}" \
  http://127.0.0.1:8200/v1/auth/approle/login
```

To inspect the current root token metadata after login:

```bash
docker compose exec -T vault sh -lc 'export VAULT_ADDR=http://127.0.0.1:8200; export VAULT_TOKEN=$(sed -n "s/^Initial Root Token: //p" /vault/file/bootstrap-init.txt); vault token lookup'
```

Vault bootstrap now seeds:

- the canonical group secret under `passcycler/groups/...`,
- the initial bootstrap lookup under `passcycler/bootstrap/users/<username>`,
- a username index under `passcycler/users/<username>`,
- per-device operator alias paths under `passcycler/devices/<hostname>`.

For the mixed demo, the seeded canonical groups are:

- `passcycler/groups/iosxe/devnet-cat8kv`
- `passcycler/groups/nxos/devnet-n9k`

Vault audit events are also forwarded into the syslog container by `syslog-ng`, which tails `/vault/logs/audit.log` from the shared Docker volume and writes those entries to `/var/log/passcycler/vault.log`.

## Incident Lifecycle

- `armed`: secret was read from Vault, waiting for login event or timeout
- `in_use`: local login was observed and the password remains valid until the current login timeout expires
- `rotating`: Ansible rotation is in progress
- `closed`: rotation completed and Vault has the new password
- `failed`: rotation failed and needs investigation or retry

Rotation is treated as successful only when the whole sequence completes:

1. the orchestrator reads the current password from Vault,
2. it changes the device password using that current credential,
3. it opens a new session with the new password and verifies login,
4. it writes the new password to Vault,
5. it closes the incident.

If the verification login fails, the incident stays failed and the orchestrator writes a failure event into syslog.

## Operational Boundaries

- The syslog receiver is intentionally simple; it should not own incident logic.
- The orchestrator is the only component that decides whether rotation is permitted.
- Vault updates happen only after successful device-side change.
- In the current DevNet sandbox, `NX-OS 9.3(5)` accepts `feature password encryption aes`, but the local `username` CLI still exposes only `password 0` and `password 5`. PassCycler therefore enables AES support but cannot force local-user `type 6` on this image.
- The DevNet demo bootstrap disables NX-OS `password strength-check` so the initial break-glass password defined in `.env.devbox` can be applied predictably during the baseline rollout.
- Operator-scoped Vault paths are useful for limiting who can reveal a secret, but they do not provide cryptographic isolation when the password itself is shared by a group.
- The repository may store Cisco sandbox credentials when they are explicitly published by the Cisco sandbox lab, but it must not store Vault tokens or other non-sandbox credentials.
- Device bootstrap must preserve unrelated static local usernames already present on the platform. PassCycler only adds and maintains its own break-glass account.
