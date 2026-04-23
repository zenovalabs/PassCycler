from pathlib import Path


def test_runtime_stack_files_exist():
    required = [
        "docker-compose.yml",
        "docker-compose.devbox.yml",
        "docker-compose.local.yml",
        "vault/config.hcl",
        "vault/bootstrap/10-enable-kv.sh",
        "vault/bootstrap/15-enable-audit.sh",
        "vault/bootstrap/20-password-policy.hcl",
        "vault/bootstrap/30-admin-policy.hcl",
        "vault/bootstrap/31-bootstrap-reader-policy.hcl",
        "vault/bootstrap/32-password-cycler-policy.hcl",
        "vault/bootstrap/33-operator-switch-1-policy.hcl",
        "vault/bootstrap/34-operator-switch-2-policy.hcl",
        "vault/bootstrap/35-configure-access-model.sh",
        "vault/bootstrap/40-seed-groups.sh",
        "vault/bootstrap/50-bootstrap-vault.sh",
        "syslog/syslog-ng.conf",
        "orchestrator/Dockerfile",
        "orchestrator/entrypoint.sh",
    ]
    missing = [path for path in required if not Path(path).exists()]
    assert not missing, f"Missing runtime files: {missing}"
