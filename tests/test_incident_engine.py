from passcycler.incident_engine import IncidentEngine
from passcycler.models import DeviceBinding, IncidentStatus
from passcycler.state_store import IncidentStore


def test_login_event_extends_timeout_for_armed_group(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    incident = store.create_armed_incident(
        group_name="switches/bratislava",
        vault_path="passcycler/groups/switches/bratislava",
        exposed_at="2026-04-20T12:00:00+00:00",
        deadline_at="2026-04-20T13:00:00+00:00",
    )

    engine = IncidentEngine(
        store=store,
        device_bindings={"sw1": DeviceBinding(group_name="switches/bratislava", username="breakglass_iosxe")},
        login_timeout_minutes=30,
    )

    action = engine.handle_login_success(
        hostname="sw1",
        username="breakglass_iosxe",
        occurred_at="2026-04-20T12:10:00+00:00",
    )

    updated = store.get_open_incident("switches/bratislava")

    assert action is None
    assert updated is not None
    assert updated.incident_id == incident.incident_id
    assert updated.status == IncidentStatus.IN_USE
    assert updated.timeout_kind == "login_timeout"
    assert updated.last_login_at == "2026-04-20T12:10:00+00:00"
    assert updated.deadline_at == "2026-04-20T12:40:00+00:00"


def test_dead_timeout_triggers_rotation_when_no_login_occurs(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    store.create_armed_incident(
        group_name="switches/bratislava",
        vault_path="passcycler/groups/switches/bratislava",
        exposed_at="2026-04-20T12:00:00+00:00",
        deadline_at="2026-04-20T13:00:00+00:00",
    )
    engine = IncidentEngine(
        store=store,
        device_bindings={"sw1": DeviceBinding(group_name="switches/bratislava", username="breakglass_iosxe")},
        login_timeout_minutes=30,
    )

    actions = engine.collect_due_rotations(now_iso="2026-04-20T13:00:00+00:00")

    assert len(actions) == 1
    assert actions[0].group_name == "switches/bratislava"
    assert actions[0].trigger_source == "dead_timeout"


def test_login_timeout_triggers_rotation_after_last_login(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    store.create_armed_incident(
        group_name="switches/bratislava",
        vault_path="passcycler/groups/switches/bratislava",
        exposed_at="2026-04-20T12:00:00+00:00",
        deadline_at="2026-04-20T13:00:00+00:00",
    )
    engine = IncidentEngine(
        store=store,
        device_bindings={"sw1": DeviceBinding(group_name="switches/bratislava", username="breakglass_iosxe")},
        login_timeout_minutes=30,
    )
    engine.handle_login_success(
        hostname="sw1",
        username="breakglass_iosxe",
        occurred_at="2026-04-20T12:20:00+00:00",
    )

    actions = engine.collect_due_rotations(now_iso="2026-04-20T12:50:00+00:00")

    assert len(actions) == 1
    assert actions[0].trigger_source == "login_timeout"


def test_login_for_wrong_username_is_ignored(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    store.create_armed_incident(
        group_name="nxos/devnet-n9k",
        vault_path="passcycler/groups/nxos/devnet-n9k",
        exposed_at="2026-04-20T12:00:00+00:00",
        deadline_at="2026-04-20T13:00:00+00:00",
    )
    engine = IncidentEngine(
        store=store,
        device_bindings={"devnet-n9k": DeviceBinding(group_name="nxos/devnet-n9k", username="breakglass_nxos")},
        login_timeout_minutes=30,
    )

    action = engine.handle_login_success(
        hostname="devnet-n9k",
        username="admin",
        occurred_at="2026-04-20T12:10:00+00:00",
    )

    incident = store.get_open_incident("nxos/devnet-n9k")
    assert action is None
    assert incident is not None
    assert incident.status == IncidentStatus.ARMED


def test_failed_incident_does_not_block_new_arm(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    first = store.create_armed_incident(
        group_name="iosxe/devnet-cat8kv",
        vault_path="passcycler/groups/iosxe/devnet-cat8kv",
        exposed_at="2026-04-20T12:00:00+00:00",
        deadline_at="2026-04-20T13:00:00+00:00",
    )
    store.transition_status(
        first.incident_id,
        status=IncidentStatus.FAILED,
        trigger_source="dead_timeout",
        timeout_kind="dead_timeout",
        error_message="ansible_rotation_failed: timeout",
    )

    second = store.create_armed_incident(
        group_name="iosxe/devnet-cat8kv",
        vault_path="passcycler/groups/iosxe/devnet-cat8kv",
        exposed_at="2026-04-20T14:00:00+00:00",
        deadline_at="2026-04-20T15:00:00+00:00",
    )

    assert second.incident_id != first.incident_id
    open_incident = store.get_open_incident("iosxe/devnet-cat8kv")
    assert open_incident is not None
    assert open_incident.incident_id == second.incident_id
    assert open_incident.status == IncidentStatus.ARMED


def test_login_does_not_reopen_rotating_incident(tmp_path):
    store = IncidentStore(tmp_path / "incidents.db")
    incident = store.create_armed_incident(
        group_name="iosxe/devnet-cat8kv",
        vault_path="passcycler/groups/iosxe/devnet-cat8kv",
        exposed_at="2026-04-20T12:00:00+00:00",
        deadline_at="2026-04-20T12:10:00+00:00",
    )
    store.transition_status(
        incident.incident_id,
        status=IncidentStatus.ROTATING,
        trigger_source="dead_timeout",
        timeout_kind="dead_timeout",
    )
    engine = IncidentEngine(
        store=store,
        device_bindings={"devnet-cat8kv": DeviceBinding(group_name="iosxe/devnet-cat8kv", username="breakglass_iosxe")},
        login_timeout_minutes=5,
    )

    action = engine.handle_login_success(
        hostname="devnet-cat8kv",
        username="breakglass_iosxe",
        occurred_at="2026-04-20T12:11:00+00:00",
    )

    updated = store.get_incident(incident.incident_id)
    assert action is None
    assert updated is not None
    assert updated.status == IncidentStatus.ROTATING
