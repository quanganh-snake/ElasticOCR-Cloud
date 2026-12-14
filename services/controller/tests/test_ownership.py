from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from elasticocr_controller.cloud_provider import OpenStackProvider, OwnershipError
from elasticocr_controller.config import load_config

EXAMPLE = Path(__file__).parents[3] / "configs/controller.example.yaml"


def server(project, pool, managed="true", operation=None):
    return SimpleNamespace(
        id=str(uuid4()),
        name="worker",
        project_id=project,
        status="ACTIVE",
        created_at=datetime.now(UTC).isoformat(),
        addresses={},
        metadata={
            "elasticocr_pool": pool,
            "elasticocr_managed": managed,
            "elasticocr_op_id": str(operation) if operation else "",
        },
    )


class FakeCompute:
    def __init__(self, servers):
        self.items = {item.id: item for item in servers}
        self.deleted = []

    def servers(self, details):
        return list(self.items.values())

    def get_server(self, server_id):
        return self.items.get(server_id)

    def delete_server(self, item, ignore_missing):
        self.deleted.append(item.id)
        del self.items[item.id]


def provider(tmp_path, servers):
    compute = FakeCompute(servers)
    cloud = SimpleNamespace(
        compute=compute, session=SimpleNamespace(get_project_id=lambda: "own-project")
    )
    return OpenStackProvider(cloud, load_config(EXAMPLE).pool, tmp_path / "cloud-init.yaml")


def test_inventory_filters_project_pool_and_managed_marker(tmp_path):
    owned = server("own-project", "elasticocr-workers")
    foreign = [
        server("wrong-project", "elasticocr-workers"),
        server("own-project", "wrong-pool"),
        server("own-project", "elasticocr-workers", "false"),
    ]
    cloud = provider(tmp_path, [owned, *foreign])
    assert [str(item.instance_id) for item in cloud.inventory()] == [owned.id]
    for item in foreign:
        with pytest.raises(OwnershipError):
            cloud.delete(UUID(item.id))
    assert cloud.connection.compute.deleted == []
    cloud.delete(UUID(owned.id))
    assert cloud.connection.compute.deleted == [owned.id]


def test_operation_lookup_only_returns_owned_matching_resource(tmp_path):
    operation = uuid4()
    matched = server("own-project", "elasticocr-workers", operation=operation)
    foreign = server("other-project", "elasticocr-workers", operation=operation)
    cloud = provider(tmp_path, [matched, foreign])
    assert [str(item.instance_id) for item in cloud.find_operation(operation)] == [matched.id]


def test_create_resolves_resources_and_marks_ownership_before_submission(tmp_path):
    operation = uuid4()
    cloud = provider(tmp_path, [])
    cloud.user_data = Path(__file__).parents[3] / "infra/cloud-init/ocr-worker.yaml"
    def resource(name, ignore_missing):
        return SimpleNamespace(id=f"id-{name}")
    cloud.connection.compute.find_image = resource
    cloud.connection.compute.find_flavor = resource
    cloud.connection.compute.find_keypair = resource
    cloud.connection.network = SimpleNamespace(find_network=resource, find_security_group=resource)
    calls = []
    cloud.connection.create_server = lambda **kwargs: calls.append(kwargs)
    cloud.create(operation, "worker2")
    assert len(calls) == 1
    assert calls[0]["network"] == "id-private"
    assert calls[0]["meta"] == {
        "elasticocr_managed": "true",
        "elasticocr_pool": "elasticocr-workers",
        "elasticocr_op_id": str(operation),
        "elasticocr_slot": "worker2",
    }
    assert calls[0]["auto_ip"] is False and calls[0]["wait"] is False
    assert calls[0]["userdata"].startswith("#cloud-config\n")
    assert "HTTP_PROXY=http://172.24.4.1:8888" in calls[0]["userdata"]


def test_address_allocation_never_reuses_an_unowned_floating_ip(tmp_path):
    owned = server("own-project", "elasticocr-workers")
    unowned = server("own-project", "other-pool")
    cloud = provider(tmp_path, [owned, unowned])
    calls = []
    cloud.connection.add_auto_ip = lambda *args, **kwargs: calls.append((args, kwargs))
    cloud.ensure_address(UUID(owned.id))
    assert calls[0][1]["reuse"] is False
    with pytest.raises(OwnershipError):
        cloud.ensure_address(UUID(unowned.id))
    assert len(calls) == 1
