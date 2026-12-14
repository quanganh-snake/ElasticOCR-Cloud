from datetime import UTC, datetime
from uuid import uuid4

import pytest
from elasticocr_controller.models import Lifecycle, Ownership, Readiness, Worker
from pydantic import ValidationError


def test_ready_worker_is_eligible_for_backend() -> None:
    worker = Worker(
        instance_id=uuid4(),
        name="elasticocr-worker-1",
        address="172.24.4.101",
        ownership=Ownership(project_id="demo-id", pool_id="elasticocr-workers", managed=True),
        lifecycle=Lifecycle.ACTIVE,
        readiness=Readiness.READY,
        inflight=0,
        cpu_percent=30,
        ram_percent=40,
        metric_timestamp=datetime.now(UTC),
        created_at=datetime.now(UTC),
    )
    assert worker.backend_eligible
    assert worker.scale_in_safe


def test_worker_not_owned_or_busy_is_not_scale_in_safe() -> None:
    worker = Worker(
        instance_id=uuid4(),
        name="unmanaged",
        address="172.24.4.102",
        ownership=Ownership(project_id="demo-id", pool_id="other", managed=False),
        lifecycle=Lifecycle.ACTIVE,
        readiness=Readiness.READY,
        inflight=1,
        cpu_percent=10,
        ram_percent=20,
        metric_timestamp=datetime.now(UTC),
        created_at=datetime.now(UTC),
    )
    assert not worker.scale_in_safe


def test_worker_rejects_invalid_metric_ranges() -> None:
    with pytest.raises(ValidationError):
        Worker(
            instance_id=uuid4(),
            name="bad-metric",
            ownership=Ownership(project_id="demo-id", pool_id="elasticocr-workers", managed=True),
            lifecycle=Lifecycle.ACTIVE,
            readiness=Readiness.READY,
            inflight=-1,
            cpu_percent=101,
            ram_percent=20,
            created_at=datetime.now(UTC),
        )
