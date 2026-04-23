from pathlib import Path


def test_standard_project_documents_exist():
    required = [
        "README.md",
        "docs/ARCHITECTURE.md",
        "DEVELOPMENT.md",
        "OPERATIONS.md",
        ".env.example",
        ".env.devbox.example",
        ".env.local.example",
        "pyproject.toml",
        "config/passcycler.yml",
        "config/passcycler.local.yml",
        "config/passcycler.devbox.yml",
        "docs/DEPLOYMENT_VARIANTS.md",
        "docs/DEVBOX_DEPLOYMENT.md",
        "docs/DEVBOX_RUNBOOK.md",
        "docs/OWN_INFRA_RUNBOOK.md",
    ]
    missing = [path for path in required if not Path(path).exists()]
    assert not missing, f"Missing files: {missing}"
