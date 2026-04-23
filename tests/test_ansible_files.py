from pathlib import Path


def test_ansible_foundation_files_exist():
    required = [
        "ansible/collections/requirements.yml",
        "ansible/inventory.devnet.yml",
        "ansible/inventory.devnet.bootstrap.yml",
        "ansible/inventory.local.example.yml",
        "ansible/inventory.example.yml",
        "ansible/group_vars/iosxe.example.yml",
        "ansible/group_vars/nxos.example.yml",
        "ansible/playbooks/bootstrap_iosxe.yml",
        "ansible/playbooks/bootstrap_nxos.yml",
        "ansible/playbooks/bootstrap_demo_lab.yml",
        "ansible/playbooks/rotate_breakglass.yml",
        "scripts/bootstrap_devbox_switches.sh",
    ]
    missing = [path for path in required if not Path(path).exists()]
    assert not missing, f"Missing ansible files: {missing}"
