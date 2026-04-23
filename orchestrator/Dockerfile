FROM python:3.11-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl ca-certificates sshpass openssh-client \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    ansible-core \
    hvac \
    paramiko \
    requests \
    pyyaml

WORKDIR /workspace

COPY config/ ./config/
COPY ansible/ ./ansible/
COPY pyproject.toml ./pyproject.toml
COPY src/ ./src/
COPY orchestrator/entrypoint.sh /entrypoint.sh

RUN ansible-galaxy collection install -r /workspace/ansible/collections/requirements.yml

RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
