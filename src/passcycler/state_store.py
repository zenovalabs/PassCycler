from __future__ import annotations

import sqlite3
import uuid
from pathlib import Path

from passcycler.models import Incident, IncidentStatus


class IncidentStore:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.ensure_schema()

    def ensure_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS incidents (
                    incident_id TEXT PRIMARY KEY,
                    group_name TEXT NOT NULL,
                    vault_path TEXT NOT NULL,
                    status TEXT NOT NULL,
                    exposed_at TEXT NOT NULL,
                    deadline_at TEXT NOT NULL,
                    trigger_source TEXT NOT NULL,
                    timeout_kind TEXT NOT NULL,
                    matched_device TEXT,
                    last_login_at TEXT,
                    error_message TEXT
                )
                """
            )
            conn.commit()

    def create_armed_incident(
        self,
        *,
        group_name: str,
        vault_path: str,
        exposed_at: str,
        deadline_at: str,
    ) -> Incident:
        existing = self.get_open_incident(group_name)
        if existing is not None:
            return existing

        incident = Incident(
            incident_id=str(uuid.uuid4()),
            group_name=group_name,
            vault_path=vault_path,
            status=IncidentStatus.ARMED,
            exposed_at=exposed_at,
            deadline_at=deadline_at,
            trigger_source="vault_read",
            timeout_kind="dead_timeout",
        )
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO incidents (
                    incident_id, group_name, vault_path, status, exposed_at,
                    deadline_at, trigger_source, timeout_kind, matched_device,
                    last_login_at, error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    incident.incident_id,
                    incident.group_name,
                    incident.vault_path,
                    incident.status.value,
                    incident.exposed_at,
                    incident.deadline_at,
                    incident.trigger_source,
                    incident.timeout_kind,
                    incident.matched_device,
                    incident.last_login_at,
                    incident.error_message,
                ),
            )
            conn.commit()
        return incident

    def get_open_incident(self, group_name: str) -> Incident | None:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT incident_id, group_name, vault_path, status, exposed_at,
                       deadline_at, trigger_source, timeout_kind, matched_device,
                       last_login_at, error_message
                FROM incidents
                WHERE group_name = ? AND status IN (?, ?, ?)
                ORDER BY exposed_at DESC
                LIMIT 1
                """,
                (
                    group_name,
                    IncidentStatus.ARMED.value,
                    IncidentStatus.IN_USE.value,
                    IncidentStatus.ROTATING.value,
                ),
            ).fetchone()
        return self._row_to_incident(row) if row else None

    def get_incident(self, incident_id: str) -> Incident | None:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT incident_id, group_name, vault_path, status, exposed_at,
                       deadline_at, trigger_source, timeout_kind, matched_device,
                       last_login_at, error_message
                FROM incidents
                WHERE incident_id = ?
                """,
                (incident_id,),
            ).fetchone()
        return self._row_to_incident(row) if row else None

    def mark_login_seen(
        self,
        incident_id: str,
        *,
        matched_device: str,
        occurred_at: str,
        deadline_at: str,
    ) -> Incident | None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                UPDATE incidents
                SET status = ?, trigger_source = ?, timeout_kind = ?, matched_device = ?,
                    last_login_at = ?, deadline_at = ?
                WHERE incident_id = ?
                """,
                (
                    IncidentStatus.IN_USE.value,
                    "syslog_login",
                    "login_timeout",
                    matched_device,
                    occurred_at,
                    deadline_at,
                    incident_id,
                ),
            )
            conn.commit()
            row = conn.execute(
                """
                SELECT incident_id, group_name, vault_path, status, exposed_at,
                       deadline_at, trigger_source, timeout_kind, matched_device,
                       last_login_at, error_message
                FROM incidents
                WHERE incident_id = ?
                """,
                (incident_id,),
            ).fetchone()
        return self._row_to_incident(row) if row else None

    def transition_status(
        self,
        incident_id: str,
        *,
        status: IncidentStatus,
        trigger_source: str,
        timeout_kind: str,
        matched_device: str | None = None,
        error_message: str | None = None,
    ) -> Incident | None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                UPDATE incidents
                SET status = ?, trigger_source = ?, timeout_kind = ?, matched_device = ?, error_message = ?
                WHERE incident_id = ?
                """,
                (status.value, trigger_source, timeout_kind, matched_device, error_message, incident_id),
            )
            conn.commit()
            row = conn.execute(
                """
                SELECT incident_id, group_name, vault_path, status, exposed_at,
                       deadline_at, trigger_source, timeout_kind, matched_device,
                       last_login_at, error_message
                FROM incidents
                WHERE incident_id = ?
                """,
                (incident_id,),
            ).fetchone()
        return self._row_to_incident(row) if row else None

    def iter_due_incidents(self, now_iso: str) -> list[Incident]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT incident_id, group_name, vault_path, status, exposed_at,
                       deadline_at, trigger_source, timeout_kind, matched_device,
                       last_login_at, error_message
                FROM incidents
                WHERE status IN (?, ?) AND deadline_at <= ?
                ORDER BY deadline_at ASC
                """,
                (IncidentStatus.ARMED.value, IncidentStatus.IN_USE.value, now_iso),
            ).fetchall()
        return [self._row_to_incident(row) for row in rows]

    @staticmethod
    def _row_to_incident(row: sqlite3.Row | tuple[str, ...]) -> Incident:
        return Incident(
            incident_id=row[0],
            group_name=row[1],
            vault_path=row[2],
            status=IncidentStatus(row[3]),
            exposed_at=row[4],
            deadline_at=row[5],
            trigger_source=row[6],
            timeout_kind=row[7],
            matched_device=row[8],
            last_login_at=row[9],
            error_message=row[10],
        )
