from __future__ import annotations

import socket


def send_syslog_notification(host: str, port: int, message: str) -> None:
    payload = f"<134>PassCycler {message}".encode("utf-8")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.sendto(payload, (host, port))
