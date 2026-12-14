"""Optional real inventory safety gate; no cloud mutation is permitted by this test."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from elasticocr_controller.cloud_provider import OpenStackProvider, OwnershipError
from elasticocr_controller.config import load_config

ROOT = Path(__file__).parents[2]


@pytest.mark.lab
def test_real_foreign_instance_is_not_deletable() -> None:
    foreign_id = os.getenv("ELASTICOCR_LAB_FOREIGN_INSTANCE_ID")
    if not foreign_id:
        pytest.skip("Set an EXISTING outside-pool VM UUID to verify ownership guard")

    import openstack

    cloud = openstack.connect(cloud=os.getenv("OS_CLOUD", "elasticocr-controller"))
    foreign = cloud.compute.get_server(foreign_id)
    assert foreign is not None
    assert foreign.project_id == cloud.session.get_project_id()
    assert foreign.metadata.get("elasticocr_pool") != "elasticocr-workers"

    def never_delete(*args: object, **kwargs: object) -> None:
        raise AssertionError("outside-pool delete reached cloud mutation adapter")

    # Supply the real resource to the guard but block any SDK delete call, even if guard regresses.
    compute = SimpleNamespace(get_server=lambda _id: foreign, delete_server=never_delete)
    connection = SimpleNamespace(session=cloud.session, compute=compute)
    config = load_config(ROOT / "configs/controller.example.yaml")
    provider = OpenStackProvider(connection, config.pool, ROOT / "infra/cloud-init/ocr-worker.yaml")
    with pytest.raises(OwnershipError):
        provider.delete(foreign.id)
