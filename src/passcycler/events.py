from __future__ import annotations

import json
import re

from passcycler.models import SyslogLoginEvent, VaultExposureEvent


SYSLOG_LOGIN_PATTERNS = (
    re.compile(r"Login Success \[user: (?P<username>[^\]]+)\]"),
    re.compile(
        r"Authentication success for user (?P<username>\S+) from (?P<source_ip>\S+)",
        re.IGNORECASE,
    ),
    re.compile(
        r"Configured from vty by (?P<username>\S+) on (?P<source_ip>\S+)@",
        re.IGNORECASE,
    ),
)
SYSLOG_HOST_RE = re.compile(r"^(?:[A-Z][a-z]{2}\s+\d+\s+\d\d:\d\d:\d\d\s+)(?P<hostname>\S+)\s+")


def parse_vault_audit_event(line: str) -> VaultExposureEvent | None:
    try:
        record = json.loads(line)
    except json.JSONDecodeError:
        return None
    if record.get("type") != "request":
        return None

    request = record.get("request", {})
    if request.get("operation") != "read":
        return None

    path = request.get("path", "")
    group_prefix = "passcycler/data/groups/"
    if path.startswith(group_prefix):
        group_name = path.removeprefix(group_prefix)
        return VaultExposureEvent(
            group_name=group_name,
            vault_path=f"passcycler/groups/{group_name}",
            actor=record.get("auth", {}).get("display_name", "unknown"),
        )

    device_prefix = "passcycler/data/devices/"
    if path.startswith(device_prefix):
        hostname = path.removeprefix(device_prefix)
        return VaultExposureEvent(
            group_name=hostname,
            vault_path=f"passcycler/devices/{hostname}",
            actor=record.get("auth", {}).get("display_name", "unknown"),
        )

    user_prefix = "passcycler/data/users/"
    if path.startswith(user_prefix):
        username = path.removeprefix(user_prefix)
        return VaultExposureEvent(
            group_name=username,
            vault_path=f"passcycler/users/{username}",
            actor=record.get("auth", {}).get("display_name", "unknown"),
        )

    bootstrap_user_prefix = "passcycler/data/bootstrap/users/"
    if path.startswith(bootstrap_user_prefix):
        username = path.removeprefix(bootstrap_user_prefix)
        return VaultExposureEvent(
            group_name=username,
            vault_path=f"passcycler/bootstrap/users/{username}",
            actor=record.get("auth", {}).get("display_name", "unknown"),
        )

    return None


def parse_syslog_event(line: str, *, hostname: str | None = None) -> SyslogLoginEvent | None:
    match = None
    for pattern in SYSLOG_LOGIN_PATTERNS:
        match = pattern.search(line)
        if match:
            break
    if match is None:
        return None

    parsed_hostname = hostname or _extract_syslog_hostname(line)
    if not parsed_hostname:
        return None

    source_ip = match.groupdict().get("source_ip")
    source_marker = "[Source: "
    if source_ip is None and source_marker in line:
        source_ip = line.split(source_marker, 1)[1].split("]", 1)[0]

    return SyslogLoginEvent(
        hostname=parsed_hostname,
        username=match.group("username"),
        source_ip=source_ip,
    )


def _extract_syslog_hostname(line: str) -> str | None:
    match = SYSLOG_HOST_RE.match(line)
    if not match:
        return None
    return match.group("hostname")
