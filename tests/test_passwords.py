from __future__ import annotations

import pytest
import requests

from passcycler.models import IncidentStatus
from passcycler.passwords import build_generate_password_url, format_generated_password
from passcycler.state_store import IncidentStore
from passcycler.vault_client import VaultClient, load_approle_file


def test_build_generate_password_url():
    url = build_generate_password_url("http://vault:8200", "passcycler-breakglass")
    assert url == "http://vault:8200/v1/sys/policies/password/passcycler-breakglass/generate"


def test_format_generated_password_uses_four_character_groups():
    assert format_generated_password("AbcdEfghIjKl") == "Abcd-Efgh-IjKl"


@pytest.mark.parametrize("raw_password", ["AbcdEfgh1234", "AbcdEfghIjK", "Abcd-EfghIjK"])
def test_format_generated_password_rejects_unexpected_shape(raw_password):
    with pytest.raises(ValueError):
        format_generated_password(raw_password)


def test_incident_store_upserts_and_reads(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    incident = store.create_armed_incident(
        group_name="switches/bratislava",
        vault_path="passcycler/groups/switches/bratislava",
        exposed_at="2026-04-20T12:00:00+00:00",
        deadline_at="2026-04-20T13:00:00+00:00",
    )

    loaded = store.get_open_incident("switches/bratislava")
    assert loaded is not None
    assert loaded.incident_id == incident.incident_id
    assert loaded.group_name == "switches/bratislava"
    assert loaded.status == IncidentStatus.ARMED


class _FakeResponse:
    def __init__(self, payload: dict, status_code: int = 200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            http_error = requests.HTTPError(f"HTTP {self.status_code}")
            http_error.response = self
            raise http_error

    def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, get_responses: list[_FakeResponse] | None = None):
        self.get_responses = list(get_responses or [])
        self.gets: list[str] = []
        self.post_responses: list[_FakeResponse] = []
        self.posts: list[tuple[str, dict]] = []

    def get(self, url, headers=None, timeout=None):
        self.gets.append(url)
        if not self.get_responses:
            raise AssertionError(f"Unexpected GET request to {url}")
        return self.get_responses.pop(0)

    def post(self, url, headers=None, json=None, timeout=None):
        self.posts.append((url, json))
        if self.post_responses:
            return self.post_responses.pop(0)
        return _FakeResponse({"ok": True})


def test_vault_client_syncs_group_username_and_device_views():
    session = _FakeSession(
        get_responses=[
            _FakeResponse(
                {
                    "data": {
                        "data": {
                            "initial_password": "initial-pass",
                            "current_password": "old-pass",
                        }
                    }
                }
            )
        ]
    )
    client = VaultClient(vault_addr="http://vault:8200", vault_token="token", session=session)

    client.sync_shared_secret_views(
        group_name="switches/bratislava",
        vault_path="passcycler/groups/switches/bratislava",
        username="breakglass",
        password="new-pass",
        devices=["sandbox-switch-1", "sandbox-switch-2"],
        password_policy="passcycler-breakglass",
        rotation_version=2,
        rotated_at="2026-04-21T10:00:00Z",
    )

    assert [url for url, _ in session.posts] == [
        "http://vault:8200/v1/passcycler/data/groups/switches/bratislava",
        "http://vault:8200/v1/passcycler/data/bootstrap/users/breakglass",
        "http://vault:8200/v1/passcycler/data/users/breakglass",
        "http://vault:8200/v1/passcycler/data/devices/sandbox-switch-1",
        "http://vault:8200/v1/passcycler/data/devices/sandbox-switch-2",
    ]
    bootstrap_payload = session.posts[1][1]["data"]
    assert bootstrap_payload["initial_password"] == "initial-pass"
    assert bootstrap_payload["current_password"] == "new-pass"
    assert bootstrap_payload["groups"] == ["switches/bratislava"]

    device_payload = session.posts[3][1]["data"]
    assert device_payload["vault_path"] == "passcycler/groups/switches/bratislava"
    assert device_payload["password"] == "new-pass"


def test_vault_client_uses_current_password_as_initial_when_username_record_missing():
    session = _FakeSession(
        get_responses=[
            _FakeResponse({}, status_code=404),
            _FakeResponse({}, status_code=404),
        ]
    )
    client = VaultClient(vault_addr="http://vault:8200", vault_token="token", session=session)

    client.sync_shared_secret_views(
        group_name="switches/bratislava",
        vault_path="passcycler/data/groups/switches/bratislava",
        username="breakglass",
        password="seed-pass",
        devices=["sandbox-switch-1"],
    )

    bootstrap_payload = session.posts[1][1]["data"]
    assert bootstrap_payload["initial_password"] == "seed-pass"


def test_vault_client_prefers_current_user_record_for_username_lookup():
    session = _FakeSession(
        get_responses=[
            _FakeResponse({"data": {"data": {"current_password": "current-pass"}}}),
        ]
    )
    client = VaultClient(vault_addr="http://vault:8200", vault_token="token", session=session)

    client.read_secret_by_username("breakglass")

    assert session.gets == ["http://vault:8200/v1/passcycler/data/users/breakglass"]


def test_vault_client_formats_generated_password():
    session = _FakeSession(
        get_responses=[
            _FakeResponse({"data": {"password": "AbcdEfghIjKl"}}),
        ]
    )
    client = VaultClient(vault_addr="http://vault:8200", vault_token="token", session=session)

    password = client.generate_password("passcycler-breakglass")

    assert password == "Abcd-Efgh-IjKl"


def test_vault_client_can_login_with_approle():
    session = _FakeSession(
        get_responses=[],
    )
    session.post_responses = [
        _FakeResponse({"auth": {"client_token": "approle-token"}})
    ]
    client = VaultClient(vault_addr="http://vault:8200", vault_token="", session=session)

    token = client.login_approle(role_id="role-id", secret_id="secret-id")

    assert token == "approle-token"
    assert client.vault_token == "approle-token"
    assert session.posts[0][0] == "http://vault:8200/v1/auth/approle/login"
    assert session.posts[0][1] == {"role_id": "role-id", "secret_id": "secret-id"}


def test_load_approle_file_reads_value(tmp_path):
    file_path = tmp_path / "role_id"
    file_path.write_text("value\n", encoding="utf-8")

    assert load_approle_file(str(file_path)) == "value"
    assert load_approle_file(str(tmp_path / "missing")) is None
