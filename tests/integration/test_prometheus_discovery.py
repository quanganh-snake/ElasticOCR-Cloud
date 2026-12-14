"""Check that configured discovery keeps only reachable, owned worker targets."""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[2]
CONFIG = ROOT / "infra/prometheus/prometheus.yml"
PROJECT = "e8fb504e-c975-470b-8682-2c1364ad3fee"


def _discovered_address(job: dict, labels: dict[str, str]) -> str | None:
    """Apply the keep and address rules to representative OpenStack metadata."""
    address = "10.0.0.15:8000"
    for rule in job["relabel_configs"]:
        source = ";".join(labels.get(label, "") for label in rule["source_labels"])
        regex = re.compile(rule.get("regex", "(.*)").replace("__ELASTICOCR_PROJECT_ID__", PROJECT))
        match = regex.fullmatch(source)
        if rule.get("action") == "keep":
            if match is None:
                return None
        elif rule.get("target_label") == "__address__" and match:
            address = rule["replacement"].replace("$1", match.group(1))
    return address


@pytest.fixture(scope="module")
def jobs() -> dict[str, dict]:
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    return {job["job_name"]: job for job in config["scrape_configs"]}


@pytest.mark.parametrize("job_name,port", [("elasticocr-node", 9100), ("elasticocr-app", 8000)])
def test_discovery_reaches_only_owned_workers(
    jobs: dict[str, dict], job_name: str, port: int
) -> None:
    job = jobs[job_name]
    assert job["openstack_sd_configs"][0]["role"] == "instance"
    assert job["openstack_sd_configs"][0]["port"] == port
    owned = {
        "__meta_openstack_instance_status": "ACTIVE",
        "__meta_openstack_project_id": PROJECT,
        "__meta_openstack_tag_elasticocr_managed": "true",
        "__meta_openstack_tag_elasticocr_pool": "elasticocr-workers",
        "__meta_openstack_public_ip": "172.24.4.97",
    }
    assert _discovered_address(job, owned) == f"172.24.4.97:{port}"
    for changed, value in (
        ("__meta_openstack_instance_status", "SHUTOFF"),
        ("__meta_openstack_project_id", "1451024e-e216-4e9b-882a-c508fe7a36f9"),
        ("__meta_openstack_tag_elasticocr_managed", "false"),
        ("__meta_openstack_tag_elasticocr_pool", "other-pool"),
        ("__meta_openstack_public_ip", ""),
    ):
        assert _discovered_address(job, {**owned, changed: value}) is None


@pytest.mark.lab
def test_live_openstack_worker_is_scraped_only_after_owned_discovery() -> None:
    """Run on the Ubuntu lab with a provisioned READY worker and monitoring access."""
    import os
    import time

    import httpx
    import openstack

    prometheus = os.getenv("ELASTICOCR_LAB_PROMETHEUS_URL")
    instance_id = os.getenv("ELASTICOCR_LAB_EXPECTED_INSTANCE_ID")
    if not prometheus or not instance_id:
        pytest.skip("Set lab Prometheus URL and expected owned worker UUID")
    cloud = openstack.connect(cloud=os.getenv("OS_CLOUD", "elasticocr-controller"))
    server = cloud.compute.get_server(instance_id)
    assert server.project_id == cloud.session.get_project_id()
    assert server.metadata["elasticocr_managed"] == "true"
    assert server.metadata["elasticocr_pool"] == "elasticocr-workers"
    expected = {"elasticocr-node", "elasticocr-app"}
    with httpx.Client(base_url=prometheus, timeout=10, trust_env=False) as client:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            response = client.get("/api/v1/targets", params={"state": "active"})
            response.raise_for_status()
            targets = response.json()["data"]["activeTargets"]
            discovered = {
                target["labels"]["job"]
                for target in targets
                if target["labels"].get("instance_id") == instance_id
                and target["health"] == "up"
            }
            if expected <= discovered:
                break
            time.sleep(2)
        else:
            pytest.fail(f"owned worker {instance_id} did not converge in Prometheus within 60s")
