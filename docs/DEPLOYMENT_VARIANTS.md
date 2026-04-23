# Deployment Variants

PassCycler should maintain two deployment variants.

## Variant 1: Cisco DevNet Sandbox

This variant targets the Cisco DevNet sandbox on [devnetsandbox.cisco.com](https://devnetsandbox.cisco.com/).
Cisco DevNet login supports GitHub, Cisco ID, Google, and Webex accounts.
The concrete sandbox currently used for this repository is [IOS XE on Cat8kv](https://devnetsandbox.cisco.com/DevNet/catalog/IOS%20XE%20on%20Cat8kv_ios-xe-cat-8kv).

Runtime location:

- deploy `vault + syslog + orchestrator` directly on the sandbox `DevBox`

Why:

- sandbox devices can route to the `DevBox`
- the reverse path to a local VPN client IP is not reliable
- local Docker port publishing on the operator laptop does not solve missing return routing from the sandbox devices

Expected demo devices:

- `Catalyst 8000v` on `10.10.20.48`
- `Nexus 9k` on `10.10.20.40`

Expected sandbox runtime host:

- `DevBox` on `10.10.20.50`

This DevBox-oriented runtime layout was prepared for that `IOS XE on Cat8kv` sandbox shape.

External ports on the `DevBox`:

- `5140/udp` for syslog ingestion
- `8200/tcp` for Vault API and Vault UI

Primary network model:

- devices send syslog to `10.10.20.50:5140`
- operators reach Vault on `10.10.20.50:8200` or through SSH port forwarding

Inventory split:

- bootstrap inventory: [ansible/inventory.devnet.bootstrap.yml](../ansible/inventory.devnet.bootstrap.yml)
- runtime inventory: [ansible/inventory.devnet.yml](../ansible/inventory.devnet.yml)

Compose invocation:

```bash
docker compose --env-file .env.devbox.example -f docker-compose.yml -f docker-compose.devbox.yml up -d
```

Easy update path on the DevBox:

```bash
./scripts/deploy_devbox.sh
```

## Variant 2: Local Deployment On Own Infrastructure

This variant targets a user-controlled infrastructure where PassCycler runs locally and manages reachable network devices.

Runtime location:

- deploy `vault + syslog + orchestrator` on the operator host or on a local server

Requirements:

- direct IP reachability from network devices to the host running the Docker stack
- direct SSH reachability from the orchestrator host to managed devices
- direct syslog reachability from managed devices to the published Docker syslog port

Expected network model:

- devices send syslog to the IP address of the Docker host
- Docker publishes `5140/udp` for syslog and `8200/tcp` for Vault
- orchestrator reaches devices over SSH without sandbox relay components

Inventory template:

- [ansible/inventory.local.example.yml](../ansible/inventory.local.example.yml)

This variant assumes a normal routed environment where the Docker host IP is reachable from the network devices in both directions.

Compose invocation:

```bash
docker compose --env-file .env.local.example -f docker-compose.yml -f docker-compose.local.yml up -d
```

Easy update path on the local Docker host:

```bash
./scripts/deploy_local.sh
```

Exact runbook:

- [OWN_INFRA_RUNBOOK.md](OWN_INFRA_RUNBOOK.md)

## Common Behavior

Both variants keep the same:

- trigger model: `Vault read -> armed -> login timeout or dead timeout -> rotate`
- Vault secret layout
- AppRole authentication for the orchestrator
- Ansible-driven password rotation
- group-based password model for v1
