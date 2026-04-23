from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml


DEFAULT_CONFIG_PATH = "config/passcycler.yml"


@dataclass
class Settings:
    vault_addr: str
    vault_token: str
    vault_password_policy: str
    vault_approle_role_id_file: str | None
    vault_approle_secret_id_file: str | None
    vault_audit_log_path: str
    syslog_path: str
    incident_db_path: str
    incident_syslog_host: str
    incident_syslog_port: int
    ansible_inventory_path: str
    ansible_rotate_playbook: str
    poll_interval_seconds: int
    login_timeout_minutes: int
    dead_timeout_minutes: int
    config_file: str

    @classmethod
    def from_sources(cls) -> "Settings":
        config_file = os.getenv("PASSCYCLER_CONFIG_FILE", DEFAULT_CONFIG_PATH)
        data = _load_yaml_config(config_file)

        timeouts = data.get("timeouts", {})
        orchestrator = data.get("orchestrator", {})
        rotation = data.get("rotation", {})

        return cls(
            vault_addr=os.getenv("VAULT_ADDR", orchestrator.get("vault_addr", "http://vault:8200")),
            vault_token=os.getenv("VAULT_TOKEN", ""),
            vault_password_policy=os.getenv(
                "VAULT_PASSWORD_POLICY", rotation.get("vault_password_policy", "passcycler-breakglass")
            ),
            vault_approle_role_id_file=os.getenv("VAULT_APPROLE_ROLE_ID_FILE"),
            vault_approle_secret_id_file=os.getenv("VAULT_APPROLE_SECRET_ID_FILE"),
            vault_audit_log_path=os.getenv(
                "VAULT_AUDIT_LOG_PATH", orchestrator.get("vault_audit_log_path", "/vault/logs/audit.log")
            ),
            syslog_path=os.getenv("SYSLOG_PATH", orchestrator.get("syslog_path", "/var/log/passcycler/network.log")),
            incident_db_path=os.getenv("INCIDENT_DB_PATH", orchestrator.get("incident_db_path", "/data/incidents.db")),
            incident_syslog_host=os.getenv("INCIDENT_SYSLOG_HOST", orchestrator.get("incident_syslog_host", "syslog")),
            incident_syslog_port=int(os.getenv("INCIDENT_SYSLOG_PORT", orchestrator.get("incident_syslog_port", 5140))),
            ansible_inventory_path=os.getenv(
                "ANSIBLE_INVENTORY_PATH",
                os.getenv("ANSIBLE_INVENTORY", orchestrator.get("ansible_inventory_path", "/workspace/ansible/inventory.example.yml")),
            ),
            ansible_rotate_playbook=os.getenv(
                "ANSIBLE_ROTATE_PLAYBOOK",
                orchestrator.get("ansible_rotate_playbook", "/workspace/ansible/playbooks/rotate_breakglass.yml"),
            ),
            poll_interval_seconds=int(orchestrator.get("poll_interval_seconds", 5)),
            login_timeout_minutes=int(timeouts.get("login_timeout_minutes", 30)),
            dead_timeout_minutes=int(timeouts.get("dead_timeout_minutes", 60)),
            config_file=config_file,
        )

    @classmethod
    def from_env(cls) -> "Settings":
        return cls.from_sources()


def _load_yaml_config(path: str) -> dict:
    config_path = Path(path)
    if not config_path.exists():
        return {}
    with config_path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_inventory_host_map(path: str) -> dict[str, str]:
    inventory = _load_yaml_config(path)
    host_map: dict[str, str] = {}
    root = inventory.get("all", inventory) if isinstance(inventory, dict) else inventory
    _collect_inventory_hosts(root, host_map)
    return host_map


def _collect_inventory_hosts(node: dict, host_map: dict[str, str]) -> None:
    if not isinstance(node, dict):
        return

    hosts = node.get("hosts", {})
    if isinstance(hosts, dict):
        for hostname, values in hosts.items():
            if not isinstance(hostname, str):
                continue
            if isinstance(values, dict):
                ansible_host = values.get("ansible_host")
                if isinstance(ansible_host, str) and ansible_host:
                    host_map[hostname] = ansible_host

    children = node.get("children", {})
    if isinstance(children, dict):
        for child in children.values():
            if isinstance(child, dict):
                _collect_inventory_hosts(child, host_map)
