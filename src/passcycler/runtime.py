from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone

from passcycler.events import parse_syslog_event, parse_vault_audit_event
from passcycler.incident_engine import IncidentEngine
from passcycler.models import DeviceBinding, VaultExposureEvent
from passcycler.notifications import send_syslog_notification
from passcycler.rotation import RotationExecutor
from passcycler.vault_client import VaultClient


class OrchestratorRuntime:
    def __init__(
        self,
        *,
        incident_engine: IncidentEngine,
        rotation_executor: RotationExecutor,
        vault_client: VaultClient,
        dead_timeout_minutes: int,
        inventory_host_map: dict[str, str] | None = None,
        incident_syslog_host: str = "syslog",
        incident_syslog_port: int = 5140,
        now_provider=None,
    ):
        self.incident_engine = incident_engine
        self.rotation_executor = rotation_executor
        self.vault_client = vault_client
        self.dead_timeout_minutes = dead_timeout_minutes
        self.inventory_host_map = inventory_host_map or {}
        self.incident_syslog_host = incident_syslog_host
        self.incident_syslog_port = incident_syslog_port
        self.now_provider = now_provider or _utcnow

    def process_vault_lines(self, lines: list[str]) -> int:
        processed = 0
        for line in lines:
            event = parse_vault_audit_event(line)
            if event is None:
                continue
            if event.actor == "approle":
                continue

            resolved_event = self._resolve_vault_exposure(event)
            if resolved_event is None:
                continue

            now_iso = self.now_provider()
            deadline_at = _extend_iso(now_iso, minutes=self.dead_timeout_minutes)
            incident, created = self.incident_engine.arm_from_vault_event(
                resolved_event,
                exposed_at=now_iso,
                deadline_at=deadline_at,
            )
            self._refresh_group_membership(resolved_event.vault_path, resolved_event.group_name)
            if not created:
                continue
            self._notify(
                {
                    "text": f"PassCycler armed {incident.group_name} via Vault read by {resolved_event.actor}",
                    "event": "incident_armed",
                    "group_name": incident.group_name,
                    "incident_id": incident.incident_id,
                    "trigger_source": "vault_read",
                    "deadline_at": incident.deadline_at,
                }
            )
            processed += 1
        return processed

    def process_syslog_lines(self, lines: list[str]) -> int:
        processed = 0
        for line in lines:
            event = parse_syslog_event(line)
            if event is None:
                continue

            self.incident_engine.handle_login_success(
                hostname=event.hostname,
                username=event.username,
                occurred_at=self.now_provider(),
            )
            processed += 1
        return processed

    def process_due_rotations(self) -> int:
        actions = self.incident_engine.collect_due_rotations(now_iso=self.now_provider())
        for action in actions:
            self._notify(
                {
                    "text": f"PassCycler rotating {action.group_name} via {action.trigger_source}",
                    "event": "rotation_started",
                    "group_name": action.group_name,
                    "incident_id": action.incident_id,
                    "trigger_source": action.trigger_source,
                    "matched_device": action.matched_device,
                }
            )
            result = self.rotation_executor.execute(action)
            payload = {
                "group_name": result.group_name,
                "incident_id": result.incident_id,
                "trigger_source": result.trigger_source,
                "status": result.status.value,
                "error_message": result.error_message,
            }
            if result.status.value == "closed":
                payload["text"] = f"PassCycler rotation succeeded for {result.group_name}"
                payload["event"] = "rotation_succeeded"
            else:
                payload["text"] = f"PassCycler rotation failed for {result.group_name}: {result.error_message}"
                payload["event"] = "rotation_failed"
                self._notify_syslog(
                    f"rotation failure group={result.group_name} incident_id={result.incident_id} reason={result.error_message}"
                )
            self._notify(payload)
        return len(actions)

    def _refresh_group_membership(self, vault_path: str, group_name: str) -> None:
        response = self.vault_client.read_group_secret(vault_path)
        payload = response.get("data", {}).get("data", {})
        username = payload.get("username")
        devices = payload.get("devices", [])
        if not username:
            return
        if isinstance(devices, str):
            devices = [item.strip().strip('"') for item in devices.strip("[]").split(",") if item.strip()]
        for hostname in devices:
            binding = DeviceBinding(
                group_name=group_name,
                username=str(username),
            )
            self.incident_engine.device_bindings[str(hostname)] = binding
            inventory_host = self.inventory_host_map.get(str(hostname))
            if inventory_host:
                self.incident_engine.device_bindings[inventory_host] = binding

    def _resolve_vault_exposure(self, event: VaultExposureEvent) -> VaultExposureEvent | None:
        if event.vault_path.startswith("passcycler/groups/"):
            return event

        if event.vault_path.startswith("passcycler/devices/"):
            hostname = event.vault_path.removeprefix("passcycler/devices/")
            response = self.vault_client.read_device_secret(hostname)
            payload = response.get("data", {}).get("data", {})
            group_name = payload.get("group_name")
            vault_path = payload.get("vault_path")
            if not group_name or not vault_path:
                return None
            return VaultExposureEvent(
                group_name=str(group_name),
                vault_path=str(vault_path),
                actor=event.actor,
            )

        if event.vault_path.startswith("passcycler/users/") or event.vault_path.startswith("passcycler/bootstrap/users/"):
            username = event.vault_path.rsplit("/", 1)[-1]
            response = self.vault_client.read_secret_by_username(username)
            payload = response.get("data", {}).get("data", {})
            group_name = payload.get("canonical_group")
            if not group_name:
                groups = payload.get("groups")
                if isinstance(groups, list) and groups:
                    group_name = groups[0]
            if not group_name:
                return None
            return VaultExposureEvent(
                group_name=str(group_name),
                vault_path=f"passcycler/groups/{group_name}",
                actor=event.actor,
            )

        return None

    def _notify(self, payload: dict) -> None:
        try:
            send_syslog_notification(
                self.incident_syslog_host,
                self.incident_syslog_port,
                json.dumps(payload, sort_keys=True),
            )
        except Exception:
            logging.exception("Failed to send syslog notification")

    def _notify_syslog(self, message: str) -> None:
        try:
            send_syslog_notification(self.incident_syslog_host, self.incident_syslog_port, message)
        except Exception:
            logging.exception("Failed to send syslog notification")


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _extend_iso(value: str, *, minutes: int) -> str:
    normalized = value.replace("Z", "+00:00")
    dt_value = datetime.fromisoformat(normalized)
    if dt_value.tzinfo is None:
        dt_value = dt_value.replace(tzinfo=timezone.utc)
    return (dt_value + timedelta(minutes=minutes)).isoformat()
