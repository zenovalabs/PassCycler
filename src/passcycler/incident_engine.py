from __future__ import annotations

from datetime import datetime, timedelta, timezone

from passcycler.models import DeviceBinding, IncidentStatus, RotationAction, VaultExposureEvent
from passcycler.state_store import IncidentStore


class IncidentEngine:
    def __init__(
        self,
        *,
        store: IncidentStore,
        device_bindings: dict[str, DeviceBinding],
        login_timeout_minutes: int = 30,
    ):
        self.store = store
        self.device_bindings = device_bindings
        self.login_timeout_minutes = login_timeout_minutes

    def arm_from_vault_event(self, event: VaultExposureEvent, *, exposed_at: str, deadline_at: str):
        existing = self.store.get_open_incident(event.group_name)
        if existing is not None:
            return existing, False
        return (
            self.store.create_armed_incident(
                group_name=event.group_name,
                vault_path=event.vault_path,
                exposed_at=exposed_at,
                deadline_at=deadline_at,
            ),
            True,
        )

    def handle_login_success(self, *, hostname: str, username: str, occurred_at: str) -> RotationAction | None:
        binding = self.device_bindings.get(hostname)
        if binding is None:
            return None

        if username != binding.username:
            return None

        incident = self.store.get_open_incident(binding.group_name)
        if incident is None:
            return None
        if incident.status not in {IncidentStatus.ARMED, IncidentStatus.IN_USE}:
            return None

        deadline_at = _extend_iso(occurred_at, minutes=self.login_timeout_minutes)
        self.store.mark_login_seen(
            incident.incident_id,
            matched_device=hostname,
            occurred_at=occurred_at,
            deadline_at=deadline_at,
        )
        return None

    def collect_due_rotations(self, *, now_iso: str) -> list[RotationAction]:
        actions: list[RotationAction] = []
        for incident in self.store.iter_due_incidents(now_iso):
            trigger_source = incident.timeout_kind
            updated = self.store.transition_status(
                incident.incident_id,
                status=IncidentStatus.ROTATING,
                trigger_source=trigger_source,
                timeout_kind=incident.timeout_kind,
                matched_device=incident.matched_device,
            )
            if updated is None:
                continue
            actions.append(
                RotationAction(
                    incident_id=updated.incident_id,
                    group_name=updated.group_name,
                    vault_path=updated.vault_path,
                    trigger_source=trigger_source,
                    timeout_kind=updated.timeout_kind,
                    matched_device=updated.matched_device,
                )
            )
        return actions


def _extend_iso(value: str, *, minutes: int) -> str:
    normalized = value.replace("Z", "+00:00")
    dt_value = datetime.fromisoformat(normalized)
    if dt_value.tzinfo is None:
        dt_value = dt_value.replace(tzinfo=timezone.utc)
    return (dt_value + timedelta(minutes=minutes)).isoformat()
