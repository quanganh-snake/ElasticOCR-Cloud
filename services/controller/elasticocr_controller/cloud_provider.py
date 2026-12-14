"""OpenStack inventory and ownership-gated worker create/delete operations."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import yaml

from .config import PoolConfig
from .models import Lifecycle, Ownership, Readiness, Worker


class OwnershipError(RuntimeError):
    """A cloud mutation targeted an instance outside this controller's pool."""


class OpenStackProvider:
    def __init__(self, connection: Any, pool: PoolConfig, user_data: Path) -> None:
        self.connection = connection
        self.pool = pool
        self.user_data = user_data
        self.project_id = connection.session.get_project_id()
        if not self.project_id:
            raise ValueError("OpenStack connection has no authenticated project ID")

    def owned(self, server: Any) -> bool:
        metadata = server.metadata or {}
        return (
            server.project_id == self.project_id
            and metadata.get("elasticocr_pool") == self.pool.id
            and metadata.get("elasticocr_managed") == "true"
        )

    @staticmethod
    def address(server: Any) -> str | None:
        for addresses in (server.addresses or {}).values():
            for address in addresses:
                if address.get("OS-EXT-IPS:type") == "floating" and address.get("addr"):
                    return str(address["addr"])
        return None

    def inventory(self) -> list[Worker]:
        workers: list[Worker] = []
        for server in self.connection.compute.servers(details=True):
            if not self.owned(server):
                continue
            status = str(server.status).upper()
            lifecycle = {
                "ACTIVE": Lifecycle.ACTIVE,
                "ERROR": Lifecycle.ERROR,
                "DELETING": Lifecycle.DELETING,
            }.get(status, Lifecycle.BUILDING)
            timestamp = server.created_at
            raw_operation = (server.metadata or {}).get("elasticocr_op_id")
            try:
                operation_id = UUID(raw_operation) if raw_operation else None
            except (ValueError, TypeError):
                operation_id = None
            created = (
                datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                if isinstance(timestamp, str)
                else timestamp
            )
            workers.append(
                Worker(
                    instance_id=UUID(str(server.id)),
                    operation_id=operation_id,
                    name=server.name,
                    address=self.address(server),
                    ownership=Ownership(
                        project_id=self.project_id, pool_id=self.pool.id, managed=True
                    ),
                    lifecycle=lifecycle,
                    readiness=Readiness.UNKNOWN,
                    created_at=created.astimezone(UTC),
                )
            )
        return workers

    def find_operation(self, operation_id: UUID) -> list[Worker]:
        return [worker for worker in self.inventory() if worker.operation_id == operation_id]

    def _resolve(self, kind: str, name: str) -> Any:
        proxy = (
            self.connection.network
            if kind in {"security_group", "network"}
            else self.connection.compute
        )
        finder = getattr(proxy, f"find_{kind}")
        item = finder(name, ignore_missing=False)
        if item is None:
            raise ValueError(f"missing OpenStack {kind}: {name}")
        return item

    def _worker_user_data(self) -> str:
        content = self.user_data.read_text(encoding="utf-8")
        if self.pool.proxy_url is None:
            return content
        payload = yaml.safe_load(content)
        if not isinstance(payload, dict) or not isinstance(payload.get("apt"), dict):
            raise ValueError("worker cloud-init has no apt proxy configuration")
        proxy = str(self.pool.proxy_url)
        payload["apt"]["http_proxy"] = proxy
        payload["apt"]["https_proxy"] = proxy
        environment_found = False
        for item in payload.get("write_files", []):
            if item.get("path") == "/etc/elasticocr/worker.env":
                lines = item["content"].splitlines()
                if not all(
                    any(line.startswith(key + "=") for line in lines)
                    for key in ("HTTP_PROXY", "HTTPS_PROXY")
                ):
                    raise ValueError("worker cloud-init is missing proxy environment variables")
                for key in ("HTTP_PROXY", "HTTPS_PROXY"):
                    lines = [
                        f"{key}={proxy}" if line.startswith(key + "=") else line for line in lines
                    ]
                item["content"] = "\n".join(lines) + "\n"
                environment_found = True
        if not environment_found:
            raise ValueError("worker cloud-init has no worker environment file")
        return "#cloud-config\n" + str(yaml.safe_dump(payload, sort_keys=False))

    def create(self, operation_id: UUID, slot: str) -> None:
        """Submit once; caller persists submitted state BEFORE calling this method."""
        image = self._resolve("image", self.pool.image)
        flavor = self._resolve("flavor", self.pool.flavor)
        network = self._resolve("network", self.pool.network)
        self._resolve("security_group", self.pool.security_group)
        self._resolve("keypair", self.pool.key_name)
        self.connection.create_server(
            name=f"elasticocr-{self.pool.id}-{str(operation_id)[:8]}",
            image=image.id,
            flavor=flavor.id,
            network=network.id,
            security_groups=[self.pool.security_group],
            key_name=self.pool.key_name,
            userdata=self._worker_user_data(),
            meta={
                "elasticocr_managed": "true",
                "elasticocr_pool": self.pool.id,
                "elasticocr_op_id": str(operation_id),
                "elasticocr_slot": slot,
            },
            auto_ip=False,
            wait=False,
        )

    def ensure_address(self, worker_id: UUID) -> None:
        """Attempt IP assignment only once per journaled operation; timeout is ambiguous."""
        server = self.connection.compute.get_server(str(worker_id))
        if not self.owned(server):
            raise OwnershipError(f"refusing address mutation of unowned instance {worker_id}")
        if not self.address(server):
            self.connection.add_auto_ip(server, reuse=False, wait=True, timeout=300)

    def delete(self, worker_id: UUID) -> None:
        server = self.connection.compute.get_server(str(worker_id))
        if server is None:
            return
        if not self.owned(server):
            raise OwnershipError(f"refusing deletion of unowned instance {worker_id}")
        self.connection.compute.delete_server(server, ignore_missing=True)
