from __future__ import annotations

from passcycler.incident_engine import IncidentEngine
from passcycler.models import DeviceBinding, IncidentStatus, RotationAction
from passcycler.runtime import OrchestratorRuntime
from passcycler.state_store import IncidentStore


class _FakeVaultClient:
    def __init__(self):
        self.read_paths: list[str] = []

    def read_group_secret(self, vault_path: str) -> dict:
        self.read_paths.append(vault_path)
        return {
            "data": {
                "data": {
                    "username": "breakglass_iosxe",
                    "devices": ["sandbox-switch-1", "sandbox-switch-2"],
                }
            }
        }

    def read_device_secret(self, hostname: str) -> dict:
        self.read_paths.append(f"device:{hostname}")
        return {
            "data": {
                "data": {
                    "hostname": hostname,
                    "group_name": "iosxe/devnet-cat8kv",
                    "username": "breakglass_iosxe",
                    "password": "current-password",
                    "vault_path": "passcycler/groups/iosxe/devnet-cat8kv",
                }
            }
        }

    def read_secret_by_username(self, username: str) -> dict:
        self.read_paths.append(f"user:{username}")
        return {
            "data": {
                "data": {
                    "username": username,
                    "canonical_group": "iosxe/devnet-cat8kv",
                    "groups": ["iosxe/devnet-cat8kv"],
                }
            }
        }


class _FakeRotationExecutor:
    def __init__(self):
        self.actions: list[RotationAction] = []

    def execute(self, action: RotationAction):
        self.actions.append(action)

        class _Result:
            incident_id = action.incident_id
            group_name = action.group_name
            status = IncidentStatus.CLOSED
            trigger_source = action.trigger_source
            error_message = None

        return _Result()


def test_runtime_arms_group_and_updates_membership_from_vault(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    device_bindings: dict[str, DeviceBinding] = {}
    incident_engine = IncidentEngine(store=store, device_bindings=device_bindings)
    runtime = OrchestratorRuntime(
        incident_engine=incident_engine,
        rotation_executor=_FakeRotationExecutor(),
        vault_client=_FakeVaultClient(),
        dead_timeout_minutes=60,
        now_provider=lambda: "2026-04-21T10:00:00+00:00",
    )

    processed = runtime.process_vault_lines(
        [
            '{"type":"request","request":{"operation":"read","path":"passcycler/data/groups/switches/bratislava"},"auth":{"display_name":"alice"}}'
        ]
    )

    assert processed == 1
    incident = store.get_open_incident("switches/bratislava")
    assert incident is not None
    assert incident.status == IncidentStatus.ARMED
    assert device_bindings == {
        "sandbox-switch-1": DeviceBinding(group_name="switches/bratislava", username="breakglass_iosxe"),
        "sandbox-switch-2": DeviceBinding(group_name="switches/bratislava", username="breakglass_iosxe"),
    }


def test_runtime_does_not_rearm_existing_open_incident(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    device_bindings: dict[str, DeviceBinding] = {}
    runtime = OrchestratorRuntime(
        incident_engine=IncidentEngine(store=store, device_bindings=device_bindings),
        rotation_executor=_FakeRotationExecutor(),
        vault_client=_FakeVaultClient(),
        dead_timeout_minutes=10,
        now_provider=lambda: "2026-04-21T10:00:00+00:00",
    )
    line = (
        '{"type":"request","request":{"operation":"read","path":"passcycler/data/groups/switches/bratislava"},'
        '"auth":{"display_name":"alice"}}'
    )

    first_processed = runtime.process_vault_lines([line])
    second_processed = runtime.process_vault_lines([line])

    assert first_processed == 1
    assert second_processed == 0
    open_incident = store.get_open_incident("switches/bratislava")
    assert open_incident is not None
    assert open_incident.status == IncidentStatus.ARMED


def test_runtime_ignores_approle_vault_reads(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    device_bindings: dict[str, DeviceBinding] = {}
    vault_client = _FakeVaultClient()
    runtime = OrchestratorRuntime(
        incident_engine=IncidentEngine(store=store, device_bindings=device_bindings),
        rotation_executor=_FakeRotationExecutor(),
        vault_client=vault_client,
        dead_timeout_minutes=60,
        now_provider=lambda: "2026-04-21T10:00:00+00:00",
    )

    processed = runtime.process_vault_lines(
        [
            '{"type":"request","request":{"operation":"read","path":"passcycler/data/groups/iosxe/devnet-cat8kv"},"auth":{"display_name":"approle"}}'
        ]
    )

    assert processed == 0
    assert store.get_open_incident("iosxe/devnet-cat8kv") is None
    assert vault_client.read_paths == []
    assert device_bindings == {}


def test_runtime_arms_group_from_device_alias_read(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    device_bindings: dict[str, DeviceBinding] = {}
    vault_client = _FakeVaultClient()
    runtime = OrchestratorRuntime(
        incident_engine=IncidentEngine(store=store, device_bindings=device_bindings),
        rotation_executor=_FakeRotationExecutor(),
        vault_client=vault_client,
        dead_timeout_minutes=60,
        now_provider=lambda: "2026-04-21T10:00:00+00:00",
    )

    processed = runtime.process_vault_lines(
        [
            '{"type":"request","request":{"operation":"read","path":"passcycler/data/devices/devnet-cat8kv"},"auth":{"display_name":"operator1"}}'
        ]
    )

    assert processed == 1
    incident = store.get_open_incident("iosxe/devnet-cat8kv")
    assert incident is not None
    assert incident.vault_path == "passcycler/groups/iosxe/devnet-cat8kv"
    assert device_bindings == {
        "sandbox-switch-1": DeviceBinding(group_name="iosxe/devnet-cat8kv", username="breakglass_iosxe"),
        "sandbox-switch-2": DeviceBinding(group_name="iosxe/devnet-cat8kv", username="breakglass_iosxe"),
    }


def test_runtime_arms_group_from_user_secret_read(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    device_bindings: dict[str, DeviceBinding] = {}
    vault_client = _FakeVaultClient()
    runtime = OrchestratorRuntime(
        incident_engine=IncidentEngine(store=store, device_bindings=device_bindings),
        rotation_executor=_FakeRotationExecutor(),
        vault_client=vault_client,
        dead_timeout_minutes=60,
        now_provider=lambda: "2026-04-21T10:00:00+00:00",
    )

    processed = runtime.process_vault_lines(
        [
            '{"type":"request","request":{"operation":"read","path":"passcycler/data/users/breakglass_iosxe"},"auth":{"display_name":"root"}}'
        ]
    )

    assert processed == 1
    incident = store.get_open_incident("iosxe/devnet-cat8kv")
    assert incident is not None
    assert incident.vault_path == "passcycler/groups/iosxe/devnet-cat8kv"
    assert "user:breakglass_iosxe" in vault_client.read_paths


def test_runtime_arms_group_from_bootstrap_user_secret_read(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    device_bindings: dict[str, DeviceBinding] = {}
    vault_client = _FakeVaultClient()
    runtime = OrchestratorRuntime(
        incident_engine=IncidentEngine(store=store, device_bindings=device_bindings),
        rotation_executor=_FakeRotationExecutor(),
        vault_client=vault_client,
        dead_timeout_minutes=60,
        now_provider=lambda: "2026-04-21T10:00:00+00:00",
    )

    processed = runtime.process_vault_lines(
        [
            '{"type":"request","request":{"operation":"read","path":"passcycler/data/bootstrap/users/breakglass_iosxe"},"auth":{"display_name":"root"}}'
        ]
    )

    assert processed == 1
    incident = store.get_open_incident("iosxe/devnet-cat8kv")
    assert incident is not None
    assert incident.vault_path == "passcycler/groups/iosxe/devnet-cat8kv"
    assert "user:breakglass_iosxe" in vault_client.read_paths


def test_runtime_consumes_syslog_login_and_due_rotation(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    device_bindings = {
        "sandbox-switch-1": DeviceBinding(group_name="switches/bratislava", username="breakglass_iosxe")
    }
    incident_engine = IncidentEngine(
        store=store,
        device_bindings=device_bindings,
        login_timeout_minutes=30,
    )
    incident = store.create_armed_incident(
        group_name="switches/bratislava",
        vault_path="passcycler/groups/switches/bratislava",
        exposed_at="2026-04-21T10:00:00+00:00",
        deadline_at="2026-04-21T11:00:00+00:00",
    )
    rotation_executor = _FakeRotationExecutor()
    runtime = OrchestratorRuntime(
        incident_engine=incident_engine,
        rotation_executor=rotation_executor,
        vault_client=_FakeVaultClient(),
        dead_timeout_minutes=60,
        now_provider=lambda: "2026-04-21T10:05:00+00:00",
    )

    processed = runtime.process_syslog_lines(
        [
            "Apr 21 10:05:00 sandbox-switch-1 %SEC_LOGIN-5-LOGIN_SUCCESS: Login Success [user: breakglass_iosxe] [Source: 10.0.0.10]"
        ]
    )

    assert processed == 1
    updated = store.get_incident(incident.incident_id)
    assert updated is not None
    assert updated.status == IncidentStatus.IN_USE
    assert updated.timeout_kind == "login_timeout"
    assert updated.matched_device == "sandbox-switch-1"

    runtime.now_provider = lambda: "2026-04-21T10:35:00+00:00"
    executed = runtime.process_due_rotations()

    assert executed == 1
    assert len(rotation_executor.actions) == 1
    assert rotation_executor.actions[0].group_name == "switches/bratislava"


def test_runtime_consumes_nxos_syslog_login(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    device_bindings = {
        "devnet-n9k": DeviceBinding(group_name="nxos/devnet-n9k", username="breakglass_nxos")
    }
    incident_engine = IncidentEngine(
        store=store,
        device_bindings=device_bindings,
        login_timeout_minutes=30,
    )
    incident = store.create_armed_incident(
        group_name="nxos/devnet-n9k",
        vault_path="passcycler/groups/nxos/devnet-n9k",
        exposed_at="2026-04-21T10:00:00+00:00",
        deadline_at="2026-04-21T11:00:00+00:00",
    )
    runtime = OrchestratorRuntime(
        incident_engine=incident_engine,
        rotation_executor=_FakeRotationExecutor(),
        vault_client=_FakeVaultClient(),
        dead_timeout_minutes=60,
        now_provider=lambda: "2026-04-21T10:05:00+00:00",
    )

    processed = runtime.process_syslog_lines(
        [
            "Apr 21 10:05:00 devnet-n9k AUTHPRIV-6-SYSTEM_MSG: pam_aaa:Authentication success for user breakglass_nxos from 10.0.0.10"
        ]
    )

    assert processed == 1
    updated = store.get_incident(incident.incident_id)
    assert updated is not None
    assert updated.status == IncidentStatus.IN_USE
    assert updated.matched_device == "devnet-n9k"


def test_runtime_consumes_nxos_vshd_config_event_from_inventory_ip(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    incident = store.create_armed_incident(
        group_name="nxos/devnet-n9k",
        vault_path="passcycler/groups/nxos/devnet-n9k",
        exposed_at="2026-04-21T10:00:00+00:00",
        deadline_at="2026-04-21T10:10:00+00:00",
    )
    runtime = OrchestratorRuntime(
        incident_engine=IncidentEngine(
            store=store,
            device_bindings={
                "devnet-n9k": DeviceBinding(group_name="nxos/devnet-n9k", username="breakglass_nxos"),
                "10.10.20.40": DeviceBinding(group_name="nxos/devnet-n9k", username="breakglass_nxos"),
            },
            login_timeout_minutes=5,
        ),
        rotation_executor=_FakeRotationExecutor(),
        vault_client=_FakeVaultClient(),
        dead_timeout_minutes=10,
        inventory_host_map={"devnet-n9k": "10.10.20.40"},
        now_provider=lambda: "2026-04-21T10:02:00+00:00",
    )

    processed = runtime.process_syslog_lines(
        [
            "Apr 23 08:24:53 10.10.20.40 2026 Apr 23 01:22:31 PST: %VSHD-5-VSHD_SYSLOG_CONFIG_I: Configured from vty by breakglass_nxos on 10.10.20.50@pts/4"
        ]
    )

    assert processed == 1
    updated = store.get_incident(incident.incident_id)
    assert updated is not None
    assert updated.status == IncidentStatus.IN_USE
    assert updated.matched_device == "10.10.20.40"
    assert updated.deadline_at == "2026-04-21T10:07:00+00:00"


def test_runtime_matches_syslog_source_ip_to_inventory_host(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    incident = store.create_armed_incident(
        group_name="iosxe/devnet-cat8kv",
        vault_path="passcycler/groups/iosxe/devnet-cat8kv",
        exposed_at="2026-04-21T10:00:00+00:00",
        deadline_at="2026-04-21T10:10:00+00:00",
    )
    runtime = OrchestratorRuntime(
        incident_engine=IncidentEngine(
            store=store,
            device_bindings={
                "devnet-cat8kv": DeviceBinding(group_name="iosxe/devnet-cat8kv", username="breakglass_iosxe"),
                "10.10.20.48": DeviceBinding(group_name="iosxe/devnet-cat8kv", username="breakglass_iosxe"),
            },
            login_timeout_minutes=5,
        ),
        rotation_executor=_FakeRotationExecutor(),
        vault_client=_FakeVaultClient(),
        dead_timeout_minutes=10,
        inventory_host_map={"devnet-cat8kv": "10.10.20.48"},
        now_provider=lambda: "2026-04-21T10:02:00+00:00",
    )

    processed = runtime.process_syslog_lines(
        [
            "Apr 21 10:02:00 10.10.20.48 %SEC_LOGIN-5-LOGIN_SUCCESS: Login Success [user: breakglass_iosxe] [Source: 10.0.0.10]"
        ]
    )

    assert processed == 1
    updated = store.get_incident(incident.incident_id)
    assert updated is not None
    assert updated.status == IncidentStatus.IN_USE
    assert updated.matched_device == "10.10.20.48"
    assert updated.deadline_at == "2026-04-21T10:07:00+00:00"
