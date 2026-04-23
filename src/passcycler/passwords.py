import re


PASSWORD_GROUP_SIZE = 4
PASSWORD_GROUP_COUNT = 3
RAW_PASSWORD_LENGTH = PASSWORD_GROUP_SIZE * PASSWORD_GROUP_COUNT


def build_generate_password_url(vault_addr: str, policy_name: str) -> str:
    return f"{vault_addr.rstrip('/')}/v1/sys/policies/password/{policy_name}/generate"


def format_generated_password(raw_password: str) -> str:
    if len(raw_password) != RAW_PASSWORD_LENGTH:
        raise ValueError(
            f"Generated password must be {RAW_PASSWORD_LENGTH} characters before formatting"
        )
    if re.search(r"[^A-Za-z]", raw_password):
        raise ValueError("Generated password must contain only ASCII letters before formatting")
    groups = [
        raw_password[index : index + PASSWORD_GROUP_SIZE]
        for index in range(0, RAW_PASSWORD_LENGTH, PASSWORD_GROUP_SIZE)
    ]
    return "-".join(groups)
