import os

from passcycler.config import Settings, load_inventory_host_map


def test_settings_load_timeouts_from_config_file(tmp_path, monkeypatch):
    config_file = tmp_path / "passcycler.yml"
    config_file.write_text(
        """
timeouts:
  login_timeout_minutes: 30
  dead_timeout_minutes: 60
orchestrator:
  incident_db_path: /tmp/incidents.db
  syslog_path: /tmp/network.log
  vault_audit_log_path: /tmp/audit.log
  poll_interval_seconds: 7
"""
    )

    monkeypatch.setenv("PASSCYCLER_CONFIG_FILE", str(config_file))
    settings = Settings.from_sources()

    assert settings.login_timeout_minutes == 30
    assert settings.dead_timeout_minutes == 60
    assert settings.incident_db_path == "/tmp/incidents.db"
    assert settings.poll_interval_seconds == 7
    assert settings.vault_approle_role_id_file is None
    assert settings.vault_approle_secret_id_file is None


def test_env_overrides_secret_fields(tmp_path, monkeypatch):
    config_file = tmp_path / "passcycler.yml"
    config_file.write_text("timeouts:\n  login_timeout_minutes: 15\n  dead_timeout_minutes: 45\n")

    monkeypatch.setenv("PASSCYCLER_CONFIG_FILE", str(config_file))
    monkeypatch.setenv("VAULT_TOKEN", "vault-token")
    monkeypatch.setenv("VAULT_APPROLE_ROLE_ID_FILE", "/tmp/role_id")
    monkeypatch.setenv("VAULT_APPROLE_SECRET_ID_FILE", "/tmp/secret_id")

    settings = Settings.from_sources()

    assert settings.vault_token == "vault-token"
    assert settings.vault_approle_role_id_file == "/tmp/role_id"
    assert settings.vault_approle_secret_id_file == "/tmp/secret_id"


def test_load_inventory_host_map_reads_ansible_hosts(tmp_path):
    inventory_file = tmp_path / "inventory.yml"
    inventory_file.write_text(
        """
all:
  children:
    iosxe:
      hosts:
        devnet-cat8kv:
          ansible_host: 10.10.20.48
    nxos:
      hosts:
        devnet-n9k:
          ansible_host: 10.10.20.40
""",
        encoding="utf-8",
    )

    host_map = load_inventory_host_map(str(inventory_file))

    assert host_map == {
        "devnet-cat8kv": "10.10.20.48",
        "devnet-n9k": "10.10.20.40",
    }
