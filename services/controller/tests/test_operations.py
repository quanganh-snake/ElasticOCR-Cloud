import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from elasticocr_controller.config import load_config
from elasticocr_controller.models import Action, OperationState, ScalingOperation, WorkerPool
from elasticocr_controller.reconciler import Journal, Reconciler
from pydantic import ValidationError
from test_reconcile_integration import Balancer, Cloud, Metrics, worker

EXAMPLE = Path(__file__).parents[3] / "configs/controller.example.yaml"


def test_operation_invariants_and_durable_round_trip(tmp_path):
    now = datetime.now(UTC)
    with pytest.raises(ValidationError):
        ScalingOperation(operation_id=uuid4(), action=Action.SCALE_IN, reason="low", planned_at=now)
    journal = Journal(tmp_path / "state.json")
    operation = ScalingOperation(
        operation_id=uuid4(),
        action=Action.SCALE_OUT,
        reason="coverage=1",
        planned_at=now,
        state=OperationState.AMBIGUOUS,
    )
    journal.operation = operation
    journal.slots[str(uuid4())] = "worker1"
    journal.save()
    restored = Journal(journal.path)
    assert restored.operation.operation_id == operation.operation_id
    assert restored.operation.state is OperationState.AMBIGUOUS
    assert restored.slots == journal.slots
    raw = json.loads(journal.path.read_text(encoding="utf-8"))
    assert raw["operation"]["reason"] == "coverage=1"


def test_three_worker_cap_and_cooldown_do_not_create_duplicates(tmp_path):
    now = datetime.now(UTC)
    config = load_config(EXAMPLE).model_copy(update={"mode": "elastic"})
    cloud = Cloud([worker(now) for _ in range(3)])
    journal = Journal(tmp_path / "state.json")
    for number, item in enumerate(cloud.workers, 1):
        journal.slots[str(item.instance_id)] = f"worker{number}"
    journal.save()
    reconciler = Reconciler(config, cloud, Metrics(), Balancer(), journal)
    reconciler.reconcile(now)
    assert len(cloud.workers) == 3 and cloud.create_calls == 0
    assert journal.operation is None


def test_journal_refuses_corrupt_slot_assignments(tmp_path):
    path = tmp_path / "state.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "operation": None,
                "last_completed": None,
                "slots": {"id1": "worker1", "id2": "worker1"},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate"):
        Journal(path)


def test_pool_counts_reject_inventory_over_limit():
    fields = dict(
        pool_id="elasticocr-workers",
        min_workers=1,
        max_workers=3,
        desired=2,
        current=3,
        ready=2,
        image="image",
        flavor="flavor",
        network="private",
        security_group="workers",
        key_name="ocr",
    )
    assert WorkerPool(**fields).current == 3
    with pytest.raises(ValidationError):
        WorkerPool(**(fields | {"current": 4}))
