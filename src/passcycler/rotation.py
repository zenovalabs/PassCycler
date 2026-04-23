from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone

from passcycler.models import IncidentStatus, RotationAction
from passcycler.state_store import IncidentStore
from passcycler.vault_client import VaultClient


@dataclass
class AnsibleRunResult:
    returncode: int
    stdout: str = ""
    stderr: str = ""

    @property
    def ok(self) -> bool:
        return self.returncode == 0


@dataclass
class RotationExecutionResult:
    incident_id: str
    group_name: str
    status: IncidentStatus
    trigger_source: str
    error_message: str | None = None


@dataclass
class GroupSecret:
    username: str
    current_password: str
    devices: list[str]
    password_policy: str | None = None
    device_type: str | None = None
    site: str | None = None
    rotation_version: int | None = None


class SubprocessAnsibleRunner:
    def __init__(self, *, inventory_path: str, playbook_path: str):
        self.inventory_path = inventory_path
        self.playbook_path = playbook_path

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
        limit = ",".join(devices)
        cmd = [
            "ansible-playbook",
            "-i",
            self.inventory_path,
            self.playbook_path,
            "--limit",
            limit,
            "-e",
            f"ansible_user={auth_username}",
            "-e",
            f"ansible_password={auth_password}",
            "-e",
            f"breakglass_username={username}",
            "-e",
            f"breakglass_password={password}",
        ]
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
        return AnsibleRunResult(
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )

    def verify_login(self, *, devices: list[str], device_type: str, username: str, password: str) -> AnsibleRunResult:
        limit = ",".join(devices)
        module_name, commands, inventory_group = _verification_target(device_type)
        cmd = [
            "ansible",
            "-i",
            self.inventory_path,
            inventory_group,
            "--limit",
            limit,
            "-m",
            module_name,
            "-a",
            json.dumps({"commands": commands}),
            "-e",
            f"ansible_user={username}",
            "-e",
            f"ansible_password={password}",
        ]
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
        return AnsibleRunResult(
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )


class RotationExecutor:
    def __init__(
        self,
        *,
        store: IncidentStore,
        vault_client: VaultClient,
        ansible_runner,
        default_password_policy: str,
        now_provider=None,
    ):
        self.store = store
        self.vault_client = vault_client
        self.ansible_runner = ansible_runner
        self.default_password_policy = default_password_policy
        self.now_provider = now_provider or _utcnow

    def execute(self, action: RotationAction) -> RotationExecutionResult:
        secret = self._load_group_secret(action.vault_path)
        username = secret.username
        devices = secret.devices
        policy_name = secret.password_policy or self.default_password_policy
        device_type = secret.device_type or _derive_device_type(action.group_name)

        new_password = self.vault_client.generate_password(policy_name)
        ansible_result = self.ansible_runner.run_rotation(
            devices=devices,
            device_type=device_type,
            auth_username=username,
            auth_password=secret.current_password,
            username=username,
            password=new_password,
        )
        if not ansible_result.ok:
            message = _build_ansible_error(ansible_result)
            self.store.transition_status(
                action.incident_id,
                status=IncidentStatus.FAILED,
                trigger_source=action.trigger_source,
                timeout_kind=action.timeout_kind,
                matched_device=action.matched_device,
                error_message=message,
            )
            return RotationExecutionResult(
                incident_id=action.incident_id,
                group_name=action.group_name,
                status=IncidentStatus.FAILED,
                trigger_source=action.trigger_source,
                error_message=message,
            )

        verify_result = self.ansible_runner.verify_login(
            devices=devices,
            device_type=device_type,
            username=username,
            password=new_password,
        )
        if not verify_result.ok:
            message = _build_verification_error(verify_result)
            self.store.transition_status(
                action.incident_id,
                status=IncidentStatus.FAILED,
                trigger_source=action.trigger_source,
                timeout_kind=action.timeout_kind,
                matched_device=action.matched_device,
                error_message=message,
            )
            return RotationExecutionResult(
                incident_id=action.incident_id,
                group_name=action.group_name,
                status=IncidentStatus.FAILED,
                trigger_source=action.trigger_source,
                error_message=message,
            )

        rotated_at = self.now_provider()
        next_rotation_version = (secret.rotation_version or 0) + 1
        try:
            self.vault_client.sync_shared_secret_views(
                group_name=action.group_name,
                vault_path=action.vault_path,
                username=username,
                password=new_password,
                devices=devices,
                device_type=secret.device_type,
                site=secret.site,
                password_policy=policy_name,
                rotation_version=next_rotation_version,
                rotated_at=rotated_at,
            )
        except Exception as exc:
            message = f"vault_sync_failed: {exc}"
            self.store.transition_status(
                action.incident_id,
                status=IncidentStatus.FAILED,
                trigger_source=action.trigger_source,
                timeout_kind=action.timeout_kind,
                matched_device=action.matched_device,
                error_message=message,
            )
            return RotationExecutionResult(
                incident_id=action.incident_id,
                group_name=action.group_name,
                status=IncidentStatus.FAILED,
                trigger_source=action.trigger_source,
                error_message=message,
            )

        self.store.transition_status(
            action.incident_id,
            status=IncidentStatus.CLOSED,
            trigger_source=action.trigger_source,
            timeout_kind=action.timeout_kind,
            matched_device=action.matched_device,
            error_message=None,
        )
        return RotationExecutionResult(
            incident_id=action.incident_id,
            group_name=action.group_name,
            status=IncidentStatus.CLOSED,
            trigger_source=action.trigger_source,
        )

    def _load_group_secret(self, vault_path: str) -> GroupSecret:
        response = self.vault_client.read_group_secret(vault_path)
        payload = response.get("data", {}).get("data", {})
        devices = _coerce_devices(payload.get("devices"))
        if not devices:
            raise ValueError(f"Vault group secret has no devices: {vault_path}")
        return GroupSecret(
            username=payload["username"],
            current_password=payload["password"],
            devices=devices,
            password_policy=payload.get("password_policy"),
            device_type=payload.get("device_type"),
            site=payload.get("site"),
            rotation_version=_coerce_int(payload.get("rotation_version")),
        )


def _coerce_devices(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.startswith("["):
            parsed = json.loads(stripped)
            return [str(item) for item in parsed]
        return [stripped]
    return [str(value)]


def _coerce_int(value) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def _build_ansible_error(result: AnsibleRunResult) -> str:
    detail = (result.stderr or result.stdout or "").strip()
    if detail:
        return f"ansible_rotation_failed: {detail}"
    return f"ansible_rotation_failed: return code {result.returncode}"


def _build_verification_error(result: AnsibleRunResult) -> str:
    detail = (result.stderr or result.stdout or "").strip()
    if detail:
        return f"password_verification_failed: {detail}"
    return f"password_verification_failed: return code {result.returncode}"


def _derive_device_type(group_name: str) -> str:
    return group_name.split("/", 1)[0]


def _verification_target(device_type: str) -> tuple[str, list[str], str]:
    normalized = device_type.lower()
    if normalized == "iosxe":
        return ("cisco.ios.ios_command", ["show version | include Cisco IOS XE"], "iosxe")
    if normalized == "nxos":
        return ("cisco.nxos.nxos_command", ["show version"], "nxos")
    raise ValueError(f"Unsupported device type for verification: {device_type}")


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()
