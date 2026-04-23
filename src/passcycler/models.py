from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class IncidentStatus(str, Enum):
    ARMED = "armed"
    IN_USE = "in_use"
    ROTATING = "rotating"
    CLOSED = "closed"
    FAILED = "failed"


@dataclass
class Incident:
    incident_id: str
    group_name: str
    vault_path: str
    status: IncidentStatus
    exposed_at: str
    deadline_at: str
    trigger_source: str = "vault_read"
    timeout_kind: str = "dead_timeout"
    matched_device: str | None = None
    last_login_at: str | None = None
    error_message: str | None = None

@dataclass
class VaultExposureEvent:
    group_name: str
    vault_path: str
    actor: str


@dataclass
class SyslogLoginEvent:
    hostname: str
    username: str
    source_ip: str | None = None


@dataclass
class DeviceBinding:
    group_name: str
    username: str


@dataclass
class RotationAction:
    incident_id: str
    group_name: str
    vault_path: str
    trigger_source: str
    timeout_kind: str
    matched_device: str | None = None
