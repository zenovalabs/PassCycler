from pathlib import Path


def test_seed_script_contains_group_user_and_device_paths():
    content = Path("vault/bootstrap/40-seed-groups.sh").read_text()

    assert "passcycler/groups/" in content
    assert "passcycler/bootstrap/users/" in content
    assert "passcycler/users/" in content
    assert "passcycler/devices/" in content


def test_access_model_script_configures_requested_roles():
    content = Path("vault/bootstrap/35-configure-access-model.sh").read_text()

    assert "passcycler-admin" in content
    assert "passcycler-bootstrap-reader" in content
    assert "passcycler-password-cycler" in content
    assert "passcycler-operator-device-1" in content
    assert "passcycler-operator-device-2" in content


def test_password_cycler_policy_can_manage_bootstrap_user_views():
    content = Path("vault/bootstrap/32-password-cycler-policy.hcl").read_text()

    assert 'path "passcycler/data/bootstrap/users/*"' in content
    assert 'path "passcycler/metadata/bootstrap/users/*"' in content
