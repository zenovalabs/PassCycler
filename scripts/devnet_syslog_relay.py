#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import socket
import sys
import time

import paramiko


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Listen for one syslog packet on the Cisco DevNet DevBox and replay it locally."
    )
    parser.add_argument("--relay-host", default="10.10.20.50")
    parser.add_argument("--relay-port", type=int, default=22)
    parser.add_argument("--relay-user", default="developer")
    parser.add_argument("--relay-password")
    parser.add_argument("--listen-port", type=int, default=5140)
    parser.add_argument("--listen-seconds", type=int, default=120)
    parser.add_argument("--local-host", default="127.0.0.1")
    parser.add_argument("--local-port", type=int, default=5140)
    return parser.parse_args()


def build_remote_listener(listen_port: int, listen_seconds: int) -> str:
    return (
        "import json, socket, time\n"
        f"deadline=time.time()+{listen_seconds}\n"
        "sock=socket.socket(socket.AF_INET, socket.SOCK_DGRAM)\n"
        f"sock.bind(('0.0.0.0',{listen_port}))\n"
        "sock.settimeout(1)\n"
        "payload=None\n"
        "while time.time() < deadline:\n"
        "    try:\n"
        "        data, addr = sock.recvfrom(65535)\n"
        "        payload={'message': data.decode('utf-8', 'replace'), 'source_ip': addr[0], 'source_port': addr[1]}\n"
        "        break\n"
        "    except socket.timeout:\n"
        "        continue\n"
        "print(json.dumps(payload or {'message': None}))\n"
    )


def replay_local(*, message: str, local_host: str, local_port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.sendto(message.encode("utf-8"), (local_host, local_port))


def main() -> int:
    args = parse_args()
    if not args.relay_password:
        print("Pass --relay-password with the current DevBox SSH password", file=sys.stderr)
        return 2
    remote_code = build_remote_listener(args.listen_port, args.listen_seconds)

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        hostname=args.relay_host,
        port=args.relay_port,
        username=args.relay_user,
        password=args.relay_password,
        look_for_keys=False,
        allow_agent=False,
        timeout=15,
    )
    try:
        stdin, stdout, stderr = client.exec_command(f"python3 -c {json.dumps(remote_code)}", timeout=args.listen_seconds + 15)
        stdin.close()
        result_line = stdout.readline().strip()
        error_output = stderr.read().decode("utf-8", "replace").strip()
    finally:
        client.close()

    if error_output:
        print(error_output, file=sys.stderr)

    if not result_line:
        print("No output returned from DevBox listener", file=sys.stderr)
        return 1

    payload = json.loads(result_line)
    message = payload.get("message")
    if not message:
        print("Timed out waiting for a DevNet syslog packet", file=sys.stderr)
        return 2

    replay_local(message=message, local_host=args.local_host, local_port=args.local_port)
    print(
        json.dumps(
            {
                "status": "replayed",
                "relay_host": args.relay_host,
                "local_target": f"{args.local_host}:{args.local_port}",
                "source_ip": payload.get("source_ip"),
                "source_port": payload.get("source_port"),
                "message": message,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
