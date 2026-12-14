"""Atomic HAProxy runtime commands for the three predeclared backend slots."""

from __future__ import annotations

import csv
import io
import ipaddress
import socket

from .config import LoadBalancerConfig


class HAProxyRuntime:
    def __init__(self, config: LoadBalancerConfig, timeout: float = 5) -> None:
        self.config = config
        self.timeout = timeout

    def _slot(self, slot: str) -> str:
        if slot not in {f"{self.config.slot_prefix}{number}" for number in (1, 2, 3)}:
            raise ValueError("slot is not one of the configured HAProxy backend slots")
        return f"{self.config.backend}/{slot}"

    def _command(self, command: str) -> str:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(self.timeout)
            connection.connect(self.config.runtime_socket)
            connection.sendall((command + "\n").encode("ascii"))
            connection.shutdown(socket.SHUT_WR)
            chunks = []
            while data := connection.recv(4096):
                chunks.append(data)
        response = b"".join(chunks).decode("utf-8", errors="replace")
        if any(
            error in response.lower()
            for error in (
                "unknown command",
                "no such server",
                "permission denied",
                "error",
                "can't",
                "failed",
            )
        ):
            raise RuntimeError(f"HAProxy rejected runtime command: {response.strip()}")
        return response

    def enable(self, slot: str, address: str) -> None:
        server = self._slot(slot)
        ipaddress.ip_address(address)
        self._command(f"set server {server} addr {address} port 8000")
        self._command(f"enable server {server}")

    def drain(self, slot: str) -> None:
        # Disable stops new requests without terminating connections already in flight.
        self._command(f"disable server {self._slot(slot)}")

    def active_sessions(self, slot: str) -> int:
        name = self._slot(slot).split("/", 1)[1]
        response = self._command("show stat")
        rows = list(csv.DictReader(io.StringIO(response.lstrip("# "))))
        for row in rows:
            if row.get("pxname") == self.config.backend and row.get("svname") == name:
                return int(row["scur"]) + int(row["qcur"])
        raise RuntimeError(f"HAProxy slot {name} missing from runtime statistics")
