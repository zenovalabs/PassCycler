# DevBox Deployment

For the Cisco DevNet sandbox, the clean network path is to run the PassCycler stack on the sandbox `DevBox` at `10.10.20.50`.
The current DevBox deployment guidance was prepared for the Cisco DevNet sandbox [IOS XE on Cat8kv](https://devnetsandbox.cisco.com/DevNet/catalog/IOS%20XE%20on%20Cat8kv_ios-xe-cat-8kv), which you can access after signing in to Cisco DevNet with GitHub, Cisco ID, Google, or Webex.

## Why This Variant

- The demo devices `10.10.20.48` and `10.10.20.40` can route to `10.10.20.50`.
- The reverse path from the sandbox back to a local VPN client IP is not reliable.
- Docker port publishing on a laptop does not solve missing reverse routing from the sandbox devices.
- A stack running on `10.10.20.50` keeps `syslog`, `Vault`, and the orchestrator on an address that is native to the sandbox topology.

## Recommended External Ports

- `5140/udp` for the `syslog` receiver
- `8200/tcp` for Vault API and Vault UI

The orchestrator does not need a published port in v1.

## Network Flow

1. `devnet-cat8kv` and `devnet-n9k` send syslog to `10.10.20.50:5140/udp`.
2. The `syslog` container writes those lines to `network.log`.
3. The orchestrator tails `network.log` and the Vault audit log.
4. Vault is reachable at `10.10.20.50:8200`.
5. Operators can open the Vault UI directly over VPN if the port is published and reachable, or use SSH port forwarding through the DevBox.

## Minimal Compose Expectations On DevBox

- `syslog` should publish `5140:5140/udp`
- `vault` should publish `8200:8200/tcp`
- `vault` should listen on `0.0.0.0:8200`
- persistent volumes should stay on the `DevBox`, not on the operator laptop

## Access Patterns

Direct access:

- Vault UI: `http://10.10.20.50:8200`
- Syslog destination from devices: `10.10.20.50:5140`

SSH tunnel fallback:

```bash
ssh -L 8200:127.0.0.1:8200 developer@10.10.20.50
```

Then open:

```text
http://127.0.0.1:8200
```

Operator workflow:

- clone the repository directly on the DevBox and run the bootstrap plus deployment commands there

## What Changes In This Repository

- Ansible inventories should point `syslog_host` to `10.10.20.50`
- operator-facing docs should treat `DevBox` as the primary sandbox runtime location
- the local `scripts/devnet_syslog_relay.py` helper becomes a fallback diagnostic tool, not the preferred demo architecture

## Bootstrap And Runtime Separation

For the DevBox variant, keep bootstrap and runtime strictly separate:

- bootstrap inventory: [ansible/inventory.devnet.bootstrap.yml](../ansible/inventory.devnet.bootstrap.yml)
- runtime inventory: [ansible/inventory.devnet.yml](../ansible/inventory.devnet.yml)

Bootstrap exists only to apply the initial baseline with the published sandbox credentials. Runtime exists for steady-state rotation and orchestrator-driven operation with the break-glass credentials.

The exact step-by-step procedure is in [DEVBOX_RUNBOOK.md](DEVBOX_RUNBOOK.md).

## What Does Not Change

- the approved trigger model
- Vault secret layout
- AppRole authentication for the orchestrator
- the two-device demo scope: `10.10.20.48` and `10.10.20.40`
