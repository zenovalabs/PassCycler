# Architecture

PassCycler follows a three-part runtime model:

- Vault stores secrets, password policies, and access-control policies for operators and automation roles.
- Syslog receives IOS XE and NX-OS telemetry and provides the event feed.
- The Python orchestrator persists incident state in SQLite and coordinates rotation actions.

## Event Flow

1. An operator reads a group secret from Vault.
2. Vault audit logging emits a read event for `passcycler/data/groups/<device_type>/<site>`.
3. The orchestrator normalizes the path to a logical group name such as `switches/bratislava` and creates an `armed` incident with a deadline derived from `config/passcycler.yml` (`10 min` by default).
4. If IOS XE or NX-OS syslog later shows a successful local login for a device mapped to that same group, the orchestrator moves the incident to `in_use` and extends the `login timeout`.
5. Every additional successful local login extends the same `login timeout` again.
6. If no login event ever appears, the orchestrator rotates on `dead timeout`.
7. If logins do appear, the orchestrator rotates only when the active `login timeout` expires after the last observed login.
8. The orchestrator asks Vault to generate a password from the configured password policy, runs Ansible, and writes the new group secret back to Vault only after device changes succeed.

## Runtime Loop

- The orchestrator polls the Vault audit log file and the syslog file on a configurable `poll_interval_seconds`.
- Vault read events from operators refresh the in-memory `device -> {group, username}` cache from the canonical Vault group secret.
- Syslog login events are correlated against that cache and extend the active login timeout for the matching incident only when the observed username matches the username defined for that device group.
- When an incident deadline expires, the orchestrator runs Ansible first and only closes the incident after the Vault sync step succeeds.

## Vault Secret Layout

- `passcycler/groups/<device_type>/<site>` is the canonical shared secret for a device group.
- `passcycler/bootstrap/users/<username>` is the initial bootstrap lookup path that Ansible can read when it only knows the username.
- `passcycler/users/<username>` is a username index that points back to the canonical group and current password.
- `passcycler/devices/<hostname>` is a per-device alias path used for operator-scoped Vault access.

The canonical record remains the group secret. Username and device paths are convenience and RBAC paths that mirror the same shared password.

## Vault Access Model

The demo access model is implemented with Vault ACL policies and auth roles:

- `passcycler-admin`
- `passcycler-bootstrap-reader`
- `passcycler-password-cycler`
- `passcycler-operator-device-1`
- `passcycler-operator-device-2`

Machine roles are bootstrapped as `AppRole`. Human operator bindings are scaffolded through `userpass` only when passwords are supplied at runtime via environment variables.

## Current Source Tree

- `src/passcycler/`: orchestrator code
- `ansible/`: bootstrap and rotation playbooks for IOS XE and NX-OS
- `vault/`: Vault runtime config and bootstrap assets
- `syslog/`: syslog-ng configuration
- `orchestrator/`: container image entrypoint and Dockerfile
- `tests/`: repository scaffold and orchestrator unit tests

## Design Rules

- Group secrets are the first-class entity; per-device passwords are out of scope for v1.
- Username is stable in v1; only the password rotates.
- Vault is the source of truth for credentials.
- SQLite is the source of truth for runtime incident state.
- `config/passcycler.yml` is the source of truth for timeout values and non-secret runtime defaults.
- Device-scoped operator access in Vault is only a path-level restriction. If a device shares a group password, any reveal of that password is effectively a reveal for the whole group.

## Deployment Variants

PassCycler supports two deployment variants:

- `DevNet sandbox`: deploy the full stack on the sandbox `DevBox`
- `Own infrastructure`: deploy the full stack locally or on a local server with direct bidirectional reachability to managed devices

The trigger model and application behavior stay the same across both variants. The main difference is network topology and where the published Docker ports are exposed.

## Demo Lab Shape

The current demo shape is a mixed two-device sandbox:

- `iosxe/devnet-cat8kv` with device alias `devnet-cat8kv`
- `nxos/devnet-n9k` with device alias `devnet-n9k`

Each group has its own break-glass username so that the Vault lookup paths under `passcycler/bootstrap/users/<username>` and `passcycler/users/<username>` remain unambiguous.

For the current Cisco DevNet sandbox, device syslog is aimed at the reachable `DevBox` host `10.10.20.50`. A small local relay tool then replays those real device log lines into the Docker `syslog` container because the sandbox devices do not have a usable return route to the local VPN client IP.

For the preferred sandbox deployment model, the full `vault + syslog + orchestrator` stack should run directly on the `DevBox`. That removes the reverse-routing problem entirely and leaves only operator UI/API access over the VPN path.
