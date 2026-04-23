# Development

Use Python 3.9+ locally. The orchestrator container itself is based on Python 3.11.

## Setup

1. Create a virtual environment.
2. Install the project in a controlled local venv:

```bash
python3 -m venv .venv
./.venv/bin/pip install -e .[dev]
./.venv/bin/pip install paramiko
```

If the repository path changed after a rename or move, recreate `.venv` instead of reusing the old one. Console scripts inside `.venv/bin/` keep absolute interpreter paths.

3. Export runtime variables from `.env.example` as needed for local experiments.
4. Adjust `config/passcycler.yml` for timeout and non-secret orchestrator behavior.
   The current defaults are `login_timeout_minutes: 5` and `dead_timeout_minutes: 10`.
5. Use `orchestrator.poll_interval_seconds` in the config file to control log polling cadence during local demos.
6. Use [ansible/inventory.devnet.bootstrap.yml](ansible/inventory.devnet.bootstrap.yml) for the published Cisco sandbox bootstrap credentials.
7. Use [ansible/inventory.devnet.yml](ansible/inventory.devnet.yml) for steady-state rotation with the current break-glass credentials.
8. In the current DevNet demo, devices send syslog to the sandbox `DevBox` relay at `10.10.20.50`, not directly to the local Docker host.
9. For a non-sandbox environment, use the same stack locally only when managed devices have direct routed access to the Docker host IP and its published ports.
10. For own infrastructure, start from [ansible/inventory.local.example.yml](ansible/inventory.local.example.yml).

Variant-specific compose commands:

```bash
docker compose --env-file .env.devbox.example -f docker-compose.yml -f docker-compose.devbox.yml config
docker compose --env-file .env.local.example -f docker-compose.yml -f docker-compose.local.yml config
```

## Verification

- Run the focused docs scaffold check with `pytest tests/test_docs_structure.py -v`.
- Run the full test suite from `tests/` as the project grows.

Recommended current commands:

```bash
./.venv/bin/python -m pytest tests/test_docs_structure.py tests/test_stack_layout.py tests/test_ansible_files.py tests/test_passwords.py tests/test_events.py tests/test_incident_engine.py tests/test_rotation.py -v
./.venv/bin/python -m ruff check src tests
./.venv/bin/python -m mypy src/passcycler
PYTHONPYCACHEPREFIX=/tmp/passcycler-pyc python3 -m compileall src
```

## Implementation Notes

- Prefer small, testable modules in `src/passcycler/`.
- Keep Docker and bootstrap assets declarative and easy to diff.
- Avoid introducing non-sandbox secrets into committed Ansible inventories or group vars.
- Cisco DevNet sandbox credentials announced by the lab may live in tracked files. Other credentials must stay out of git.
- The current `NX-OS 9.3(5)` sandbox image accepts `feature password encryption aes`, but the local `username` CLI still exposes only `password 0` and `password 5`. Do not assume local-user `type 6` is available on this image.
- The DevNet demo bootstrap intentionally disables NX-OS `password strength-check` so the configured initial break-glass password from `.env.devbox` is accepted consistently during sandbox setup.
- Use [scripts/devnet_syslog_relay.py](scripts/devnet_syslog_relay.py) when you need to bridge real device syslog from the sandbox `DevBox` into the local `syslog` container during a demo.
- Keep sandbox-specific assumptions out of the own-infrastructure variant. In a routed local environment, devices should send syslog directly to the Docker host IP.
