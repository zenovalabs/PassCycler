from __future__ import annotations

from pathlib import Path

import requests

from passcycler.passwords import build_generate_password_url, format_generated_password


class VaultClient:
    def __init__(self, *, vault_addr: str, vault_token: str, session: requests.Session | None = None):
        self.vault_addr = vault_addr.rstrip("/")
        self.vault_token = vault_token
        self.session = session or requests.Session()

    @property
    def headers(self) -> dict[str, str]:
        return {
            "X-Vault-Token": self.vault_token,
            "Content-Type": "application/json",
        }

    def generate_password(self, policy_name: str) -> str:
        url = build_generate_password_url(self.vault_addr, policy_name)
        response = self.session.get(url, headers=self.headers, timeout=30)
        response.raise_for_status()
        payload = response.json()
        return format_generated_password(payload["data"]["password"])

    def login_approle(self, *, role_id: str, secret_id: str) -> str:
        url = f"{self.vault_addr}/v1/auth/approle/login"
        response = self.session.post(
            url,
            json={"role_id": role_id, "secret_id": secret_id},
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        token = payload["auth"]["client_token"]
        self.vault_token = token
        return token

    def read_group_secret(self, vault_path: str) -> dict:
        read_path = _normalize_kv_data_path(vault_path)
        url = f"{self.vault_addr}/v1/{read_path}"
        response = self.session.get(url, headers=self.headers, timeout=30)
        response.raise_for_status()
        return response.json()

    def read_secret_by_username(self, username: str) -> dict:
        primary_path = f"passcycler/data/users/{username}"
        try:
            return self.read_group_secret(primary_path)
        except requests.HTTPError as exc:
            status_code = exc.response.status_code if exc.response is not None else None
            if status_code != 404:
                raise
        fallback_path = f"passcycler/data/bootstrap/users/{username}"
        return self.read_group_secret(fallback_path)

    def read_device_secret(self, hostname: str) -> dict:
        path = f"passcycler/data/devices/{hostname}"
        return self.read_group_secret(path)

    def write_group_secret(self, vault_path: str, payload: dict) -> dict:
        write_path = _normalize_kv_data_path(vault_path)
        url = f"{self.vault_addr}/v1/{write_path}"
        response = self.session.post(url, headers=self.headers, json={"data": payload}, timeout=30)
        response.raise_for_status()
        return response.json()

    def sync_shared_secret_views(
        self,
        *,
        group_name: str,
        vault_path: str,
        username: str,
        password: str,
        devices: list[str],
        device_type: str | None = None,
        site: str | None = None,
        password_policy: str | None = None,
        rotation_version: int | str | None = None,
        rotated_at: str | None = None,
    ) -> dict[str, dict]:
        canonical_path = _normalize_group_logical_path(vault_path)
        current_initial_password = self._resolve_initial_password(username=username, current_password=password)

        derived_device_type, derived_site = _split_group_name(group_name)
        group_payload = {
            "group_name": group_name,
            "device_type": device_type or derived_device_type,
            "site": site or derived_site,
            "username": username,
            "password": password,
            "devices": devices,
        }
        if password_policy is not None:
            group_payload["password_policy"] = password_policy
        if rotation_version is not None:
            group_payload["rotation_version"] = str(rotation_version)
        if rotated_at is not None:
            group_payload["rotated_at"] = rotated_at

        responses = {
            "group": self.write_group_secret(canonical_path, group_payload),
            "bootstrap_user": self.write_group_secret(
                f"passcycler/bootstrap/users/{username}",
                {
                    "username": username,
                    "initial_password": current_initial_password,
                    "current_password": password,
                    "canonical_group": group_name,
                    "groups": [group_name],
                    "devices": devices,
                },
            ),
            "user": self.write_group_secret(
                f"passcycler/users/{username}",
                {
                    "username": username,
                    "current_password": password,
                    "canonical_group": group_name,
                    "groups": [group_name],
                    "devices": devices,
                },
            ),
        }

        for hostname in devices:
            responses[f"device:{hostname}"] = self.write_group_secret(
                f"passcycler/devices/{hostname}",
                {
                    "hostname": hostname,
                    "group_name": group_name,
                    "username": username,
                    "password": password,
                    "vault_path": canonical_path,
                },
            )

        return responses

    def _resolve_initial_password(self, *, username: str, current_password: str) -> str:
        try:
            response = self.read_secret_by_username(username)
        except requests.HTTPError as exc:
            status_code = exc.response.status_code if exc.response is not None else None
            if status_code == 404:
                return current_password
            raise

        payload = _extract_kv_data(response)
        return payload.get("initial_password", current_password)


def _normalize_kv_data_path(vault_path: str) -> str:
    write_path = vault_path.strip("/")
    if write_path.startswith("passcycler/data/"):
        return write_path
    if write_path.startswith("passcycler/groups/"):
        return write_path.replace("passcycler/groups/", "passcycler/data/groups/", 1)
    if write_path.startswith("passcycler/bootstrap/users/"):
        return write_path.replace("passcycler/bootstrap/users/", "passcycler/data/bootstrap/users/", 1)
    if write_path.startswith("passcycler/users/"):
        return write_path.replace("passcycler/users/", "passcycler/data/users/", 1)
    if write_path.startswith("passcycler/devices/"):
        return write_path.replace("passcycler/devices/", "passcycler/data/devices/", 1)
    return write_path


def _normalize_group_logical_path(vault_path: str) -> str:
    normalized = vault_path.strip("/")
    if normalized.startswith("passcycler/data/groups/"):
        return normalized.replace("passcycler/data/groups/", "passcycler/groups/", 1)
    return normalized


def _extract_kv_data(payload: dict) -> dict:
    return payload.get("data", {}).get("data", {})


def _split_group_name(group_name: str) -> tuple[str | None, str | None]:
    parts = group_name.split("/", 1)
    if len(parts) != 2:
        return None, None
    return parts[0], parts[1]


def load_approle_file(path: str | None) -> str | None:
    if not path:
        return None
    file_path = Path(path)
    if not file_path.exists():
        return None
    value = file_path.read_text(encoding="utf-8").strip()
    return value or None
