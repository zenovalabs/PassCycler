from __future__ import annotations

from passcycler.incident_engine import IncidentEngine
from passcycler.models import DeviceBinding, IncidentStatus, RotationAction, VaultExposureEvent
from passcycler.rotation import AnsibleRunResult, RotationExecutor
from passcycler.state_store import IncidentStore


class _FakeVaultClient:
    def __init__(self, *, sync_error: Exception | None = None):
        self.sync_error = sync_error
        self.generated_policies: list[str] = []
        self.synced: list[dict] = []

    def read_group_secret(self, vault_path: str) -> dict:
        return {
            "data": {
                "data": {
                    "username": "breakglass",
                    "password": "current-password",
                    "devices": '["sandbox-switch-1","sandbox-switch-2"]',
                    "password_policy": "passcycler-breakglass",
                    "device_type": "iosxe",
                    "site": "bratislava",
                    "rotation_version": "1",
                }
            }
        }

    def generate_password(self, policy_name: str) -> str:
        self.generated_policies.append(policy_name)
        return "Abcd-Efgh-IjKl"

    def sync_shared_secret_views(self, **kwargs):
        if self.sync_error is not None:
            raise self.sync_error
        self.synced.append(kwargs)
        return {"group": {"ok": True}}


class _FakeAnsibleRunner:
    def __init__(self, result: AnsibleRunResult, verify_result: AnsibleRunResult | None = None):
        self.result = result
        self.verify_result = verify_result or AnsibleRunResult(returncode=0, stdout="verified")
        self.calls: list[dict] = []
        self.verify_calls: list[dict] = []

    def run_rotation(
        self,
        *,
        devices: list[str],
        device_type: str,
        auth_username: str,
        auth_password: str,
        username: str,
        password: str,
    ) -> AnsibleRunResult:
        self.calls.append(
            {
                "devices": devices,
                "device_type": device_type,
                "auth_username": auth_username,
                "auth_password": auth_password,
                "username": username,
                "password": password,
            }
        )
        return self.result

    def verify_login(self, *, devices: list[str], device_type: str, username: str, password: str) -> AnsibleRunResult:
        self.verify_calls.append(
            {
                "devices": devices,
                "device_type": device_type,
                "username": username,
                "password": password,
            }
        )
        return self.verify_result


def _create_rotating_action(store: IncidentStore) -> RotationAction:
    engine = IncidentEngine(
        store=store,
        device_bindings={"sandbox-switch-1": DeviceBinding(group_name="switches/bratislava", username="breakglass")},
        login_timeout_minutes=30,
    )
    incident, created = engine.arm_from_vault_event(
        VaultExposureEvent(
            group_name="switches/bratislava",
            vault_path="passcycler/groups/switches/bratislava",
            actor="operator1",
        ),
        exposed_at="2026-04-21T09:00:00+00:00",
        deadline_at="2026-04-21T09:30:00+00:00",
    )
    assert created is True
    actions = engine.collect_due_rotations(now_iso="2026-04-21T09:30:00+00:00")
    assert len(actions) == 1
    assert actions[0].incident_id == incident.incident_id
    return actions[0]


def test_rotation_executor_closes_incident_after_ansible_and_vault_sync(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    action = _create_rotating_action(store)
    vault_client = _FakeVaultClient()
    ansible_runner = _FakeAnsibleRunner(AnsibleRunResult(returncode=0, stdout="ok"))
    executor = RotationExecutor(
        store=store,
        vault_client=vault_client,
        ansible_runner=ansible_runner,
        default_password_policy="passcycler-breakglass",
        now_provider=lambda: "2026-04-21T09:31:00+00:00",
    )

    result = executor.execute(action)

    assert result.status == IncidentStatus.CLOSED
    assert vault_client.generated_policies == ["passcycler-breakglass"]
    assert ansible_runner.calls == [
        {
            "devices": ["sandbox-switch-1", "sandbox-switch-2"],
            "device_type": "iosxe",
            "auth_username": "breakglass",
            "auth_password": "current-password",
            "username": "breakglass",
            "password": "Abcd-Efgh-IjKl",
        }
    ]
    assert ansible_runner.verify_calls == [
        {
            "devices": ["sandbox-switch-1", "sandbox-switch-2"],
            "device_type": "iosxe",
            "username": "breakglass",
            "password": "Abcd-Efgh-IjKl",
        }
    ]
    assert vault_client.synced[0]["rotation_version"] == 2
    assert vault_client.synced[0]["rotated_at"] == "2026-04-21T09:31:00+00:00"
    stored = store.get_incident(action.incident_id)
    assert stored is not None
    assert stored.status == IncidentStatus.CLOSED
    assert stored.error_message is None


def test_rotation_executor_marks_failed_when_ansible_fails(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    action = _create_rotating_action(store)
    vault_client = _FakeVaultClient()
    ansible_runner = _FakeAnsibleRunner(
        AnsibleRunResult(returncode=2, stderr="device unreachable")
    )
    executor = RotationExecutor(
        store=store,
        vault_client=vault_client,
        ansible_runner=ansible_runner,
        default_password_policy="passcycler-breakglass",
    )

    result = executor.execute(action)

    assert result.status == IncidentStatus.FAILED
    assert result.error_message == "ansible_rotation_failed: device unreachable"
    assert vault_client.synced == []
    assert ansible_runner.verify_calls == []
    stored = store.get_incident(action.incident_id)
    assert stored is not None
    assert stored.status == IncidentStatus.FAILED
    assert stored.error_message == "ansible_rotation_failed: device unreachable"


def test_rotation_executor_marks_failed_when_vault_sync_fails(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    action = _create_rotating_action(store)
    vault_client = _FakeVaultClient(sync_error=RuntimeError("permission denied"))
    ansible_runner = _FakeAnsibleRunner(AnsibleRunResult(returncode=0, stdout="ok"))
    executor = RotationExecutor(
        store=store,
        vault_client=vault_client,
        ansible_runner=ansible_runner,
        default_password_policy="passcycler-breakglass",
    )

    result = executor.execute(action)

    assert result.status == IncidentStatus.FAILED
    assert result.error_message == "vault_sync_failed: permission denied"
    assert len(ansible_runner.calls) == 1
    stored = store.get_incident(action.incident_id)
    assert stored is not None
    assert stored.status == IncidentStatus.FAILED
    assert stored.error_message == "vault_sync_failed: permission denied"


def test_rotation_executor_marks_failed_when_new_password_verification_fails(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    action = _create_rotating_action(store)
    vault_client = _FakeVaultClient()
    ansible_runner = _FakeAnsibleRunner(
        AnsibleRunResult(returncode=0, stdout="ok"),
        verify_result=AnsibleRunResult(returncode=2, stderr="Authentication failed."),
    )
    executor = RotationExecutor(
        store=store,
        vault_client=vault_client,
        ansible_runner=ansible_runner,
        default_password_policy="passcycler-breakglass",
    )

    result = executor.execute(action)

    assert result.status == IncidentStatus.FAILED
    assert result.error_message == "password_verification_failed: Authentication failed."
    assert len(ansible_runner.calls) == 1
    assert len(ansible_runner.verify_calls) == 1
    assert vault_client.synced == []
    stored = store.get_incident(action.incident_id)
    assert stored is not None
    assert stored.status == IncidentStatus.FAILED
    assert stored.error_message == "password_verification_failed: Authentication failed."
