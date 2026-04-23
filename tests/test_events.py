from passcycler.events import parse_syslog_event, parse_vault_audit_event


def test_parse_vault_audit_read_event():
    line = (
        '{"type":"request","request":{"operation":"read","path":"passcycler/data/groups/switches/bratislava"},'
        '"auth":{"display_name":"alice"}}'
    )

    event = parse_vault_audit_event(line)

    assert event is not None
    assert event.group_name == "switches/bratislava"
    assert event.actor == "alice"
    assert event.vault_path == "passcycler/groups/switches/bratislava"


def test_parse_vault_audit_device_alias_read_event():
    line = (
        '{"type":"request","request":{"operation":"read","path":"passcycler/data/devices/devnet-cat8kv"},'
        '"auth":{"display_name":"operator1"}}'
    )

    event = parse_vault_audit_event(line)

    assert event is not None
    assert event.group_name == "devnet-cat8kv"
    assert event.actor == "operator1"
    assert event.vault_path == "passcycler/devices/devnet-cat8kv"


def test_parse_vault_audit_user_read_event():
    line = (
        '{"type":"request","request":{"operation":"read","path":"passcycler/data/users/breakglass_iosxe"},'
        '"auth":{"display_name":"root"}}'
    )

    event = parse_vault_audit_event(line)

    assert event is not None
    assert event.group_name == "breakglass_iosxe"
    assert event.actor == "root"
    assert event.vault_path == "passcycler/users/breakglass_iosxe"


def test_parse_vault_audit_bootstrap_user_read_event():
    line = (
        '{"type":"request","request":{"operation":"read","path":"passcycler/data/bootstrap/users/breakglass_iosxe"},'
        '"auth":{"display_name":"root"}}'
    )

    event = parse_vault_audit_event(line)

    assert event is not None
    assert event.group_name == "breakglass_iosxe"
    assert event.actor == "root"
    assert event.vault_path == "passcycler/bootstrap/users/breakglass_iosxe"


def test_parse_syslog_local_login():
    line = (
        "Apr 20 12:30:00 sw1 %SEC_LOGIN-5-LOGIN_SUCCESS: Login Success "
        "[user: breakglass] [Source: 10.0.0.10] [localport: 22] at 12:30:00 UTC Mon Apr 20 2026"
    )

    event = parse_syslog_event(line, hostname="sw1")

    assert event is not None
    assert event.hostname == "sw1"
    assert event.username == "breakglass"


def test_parse_syslog_local_login_without_explicit_hostname():
    line = (
        "Apr 20 12:30:00 sw1 %SEC_LOGIN-5-LOGIN_SUCCESS: Login Success "
        "[user: breakglass] [Source: 10.0.0.10] [localport: 22]"
    )

    event = parse_syslog_event(line)

    assert event is not None
    assert event.hostname == "sw1"


def test_parse_nxos_syslog_local_login():
    line = (
        "Apr 20 12:30:00 devnet-n9k AUTHPRIV-6-SYSTEM_MSG: "
        "pam_aaa:Authentication success for user breakglass_nxos from 10.0.0.10"
    )

    event = parse_syslog_event(line)

    assert event is not None
    assert event.hostname == "devnet-n9k"
    assert event.username == "breakglass_nxos"
    assert event.source_ip == "10.0.0.10"


def test_parse_nxos_vshd_configured_from_vty_event():
    line = (
        "Apr 23 08:24:53 10.10.20.40 2026 Apr 23 01:22:31 PST: "
        "%VSHD-5-VSHD_SYSLOG_CONFIG_I: Configured from vty by breakglass_nxos "
        "on 10.10.20.50@pts/4"
    )

    event = parse_syslog_event(line)

    assert event is not None
    assert event.hostname == "10.10.20.40"
    assert event.username == "breakglass_nxos"
    assert event.source_ip == "10.10.20.50"


def test_parse_vault_audit_event_ignores_invalid_json():
    assert parse_vault_audit_event("not-json") is None
