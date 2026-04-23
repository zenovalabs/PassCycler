from __future__ import annotations

import logging
import time

from passcycler.config import Settings, load_inventory_host_map
from passcycler.incident_engine import IncidentEngine
from passcycler.rotation import RotationExecutor, SubprocessAnsibleRunner
from passcycler.runtime import OrchestratorRuntime
from passcycler.state_store import IncidentStore
from passcycler.vault_client import VaultClient, load_approle_file
from passcycler.watchers import FileTailReader


def _authenticate_vault_client(vault_client: VaultClient, settings: Settings) -> None:
    if settings.vault_token:
        return

    role_id = load_approle_file(settings.vault_approle_role_id_file)
    secret_id = load_approle_file(settings.vault_approle_secret_id_file)
    if not role_id or not secret_id:
        raise RuntimeError("No Vault token or AppRole credentials available for orchestrator")
    vault_client.login_approle(role_id=role_id, secret_id=secret_id)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = Settings.from_sources()
    store = IncidentStore(settings.incident_db_path)
    store.ensure_schema()
    vault_client = VaultClient(vault_addr=settings.vault_addr, vault_token=settings.vault_token)
    _authenticate_vault_client(vault_client, settings)
    inventory_host_map = load_inventory_host_map(settings.ansible_inventory_path)
    device_bindings = {}
    incident_engine = IncidentEngine(
        store=store,
        device_bindings=device_bindings,
        login_timeout_minutes=settings.login_timeout_minutes,
    )
    ansible_runner = SubprocessAnsibleRunner(
        inventory_path=settings.ansible_inventory_path,
        playbook_path=settings.ansible_rotate_playbook,
    )
    rotation_executor = RotationExecutor(
        store=store,
        vault_client=vault_client,
        ansible_runner=ansible_runner,
        default_password_policy=settings.vault_password_policy,
    )
    runtime = OrchestratorRuntime(
        incident_engine=incident_engine,
        rotation_executor=rotation_executor,
        vault_client=vault_client,
        dead_timeout_minutes=settings.dead_timeout_minutes,
        inventory_host_map=inventory_host_map,
        incident_syslog_host=settings.incident_syslog_host,
        incident_syslog_port=settings.incident_syslog_port,
    )
    vault_reader = FileTailReader(settings.vault_audit_log_path)
    syslog_reader = FileTailReader(settings.syslog_path)
    logging.info("PassCycler orchestrator starting")
    logging.info("Config file: %s", settings.config_file)
    logging.info("Vault audit log path: %s", settings.vault_audit_log_path)
    logging.info("Syslog path: %s", settings.syslog_path)
    logging.info("Incident DB path: %s", settings.incident_db_path)
    logging.info(
        "Timeouts: login=%s min dead=%s min",
        settings.login_timeout_minutes,
        settings.dead_timeout_minutes,
    )
    logging.info("Poll interval: %s sec", settings.poll_interval_seconds)

    while True:
        runtime.process_vault_lines(vault_reader.read_new_lines())
        runtime.process_syslog_lines(syslog_reader.read_new_lines())
        runtime.process_due_rotations()
        time.sleep(settings.poll_interval_seconds)


if __name__ == "__main__":
    main()
