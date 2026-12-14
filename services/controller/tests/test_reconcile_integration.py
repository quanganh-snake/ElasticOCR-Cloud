from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from elasticocr_controller.config import load_config
from elasticocr_controller.metrics_provider import Observation
from elasticocr_controller.models import Lifecycle, OperationState, Ownership, Readiness, Worker
from elasticocr_controller.reconciler import Journal, Reconciler

EXAMPLE = Path(__file__).parents[3] / "configs/controller.example.yaml"


def worker(at, operation_id=None):
    identifier = uuid4()
    return Worker(
        instance_id=identifier,
        operation_id=operation_id,
        name=f"worker-{identifier}",
        address="172.24.4.101",
        lifecycle=Lifecycle.ACTIVE,
        readiness=Readiness.READY,
        ownership=Ownership(project_id="project", pool_id="elasticocr-workers", managed=True),
        created_at=at,
    )


class Cloud:
    project_id = "project"

    def __init__(self, workers, *, timeout_on_create=False, timeout_on_delete=False):
        self.workers = workers
        self.create_calls = 0
        self.delete_calls = 0
        self.timeout_on_create = timeout_on_create
        self.timeout_on_delete = timeout_on_delete

    def inventory(self):
        return list(self.workers)

    def find_operation(self, operation_id):
        return [item for item in self.workers if item.operation_id == operation_id]

    def create(self, operation_id, slot):
        self.create_calls += 1
        if not self.timeout_on_create:
            self.workers.append(worker(datetime.now(UTC), operation_id))
        else:
            raise TimeoutError("cloud submission unknown")

    def ensure_address(self, worker_id):
        raise AssertionError("unexpected allocation")

    def delete(self, worker_id):
        self.delete_calls += 1
        if self.timeout_on_delete:
            raise TimeoutError("cloud deletion unknown")
        self.workers = [item for item in self.workers if item.instance_id != worker_id]


class Metrics:
    low = False

    def observe(self, ids, policy, now):
        return Observation(
            not self.low,
            self.low,
            bool(ids),
            frozenset(ids),
            {item: 0 for item in ids},
            {item: now.timestamp() for item in ids},
            {item: 90 if not self.low else 10 for item in ids},
            1,
            "complete",
        )


class Balancer:
    def __init__(self):
        self.enabled = set()
        self.drained = []
        self.sessions = 0

    def enable(self, slot, address):
        self.enabled.add(slot)

    def drain(self, slot):
        self.enabled.discard(slot)
        self.drained.append(slot)

    def active_sessions(self, slot):
        return self.sessions


def controller(tmp_path, cloud, metrics, balancer, first):
    config = load_config(EXAMPLE).model_copy(update={"mode": "elastic"})
    journal = Journal(tmp_path / "state.json")
    if first and cloud.workers:
        journal.slots[str(cloud.workers[0].instance_id)] = "worker1"
        journal.save()
    return Reconciler(config, cloud, metrics, balancer, journal)


def test_timeout_and_restart_never_repeat_create_without_inventory_proof(tmp_path):
    now = datetime(2026, 1, 1, tzinfo=UTC)
    cloud = Cloud([worker(now)], timeout_on_create=True)
    metrics, balancer = Metrics(), Balancer()
    first = controller(tmp_path, cloud, metrics, balancer, True)
    first.reconcile(now)
    assert cloud.create_calls == 1
    assert first.journal.operation.state is OperationState.AMBIGUOUS
    resumed = controller(tmp_path, cloud, metrics, balancer, False)
    resumed.reconcile(now + timedelta(seconds=16))
    assert cloud.create_calls == 1
    assert len(cloud.workers) == 1
    # A late-arriving worker with the same metadata resolves the operation without another create.
    cloud.workers.append(worker(now, resumed.journal.operation.operation_id))
    resumed.reconcile(now + timedelta(seconds=32))
    assert resumed.journal.operation.state is OperationState.COMPLETED
    assert cloud.create_calls == 1
    assert len(cloud.workers) == 2
    assert "worker2" in balancer.enabled
    resumed.reconcile(now + timedelta(seconds=33))
    assert cloud.create_calls == 1  # cooldown, not a second scale-out


def test_disable_then_fresh_zero_and_zero_sessions_before_single_delete(tmp_path):
    now = datetime(2026, 1, 1, tzinfo=UTC)
    old, newest = worker(now), worker(now + timedelta(seconds=1))
    cloud = Cloud([old, newest], timeout_on_delete=True)
    metrics, balancer = Metrics(), Balancer()
    metrics.low = True
    reconciler = controller(tmp_path, cloud, metrics, balancer, True)
    reconciler.journal.slots[str(newest.instance_id)] = "worker2"
    reconciler.journal.save()
    balancer.sessions = 1
    reconciler.reconcile(now + timedelta(seconds=10))
    assert "worker2" in balancer.drained and cloud.delete_calls == 0
    reconciler.reconcile(now + timedelta(seconds=25))
    assert cloud.delete_calls == 0
    balancer.sessions = 0
    reconciler.reconcile(now + timedelta(seconds=40))
    assert cloud.delete_calls == 1
    restarted = controller(tmp_path, cloud, metrics, balancer, False)
    restarted.reconcile(now + timedelta(seconds=55))
    assert cloud.delete_calls == 1  # ambiguous: still present; no second delete
    cloud.workers.remove(newest)
    restarted.reconcile(now + timedelta(seconds=70))
    assert restarted.journal.operation.state is OperationState.COMPLETED
    assert len(cloud.workers) == 1


def test_observe_only_routes_ready_owned_worker_without_cloud_mutation(tmp_path):
    now = datetime(2026, 1, 1, tzinfo=UTC)
    cloud, metrics, balancer = Cloud([worker(now)]), Metrics(), Balancer()
    reconciler = controller(tmp_path, cloud, metrics, balancer, False)
    reconciler.config = reconciler.config.model_copy(update={"mode": "observe"})
    reconciler.reconcile(now)
    assert cloud.create_calls == cloud.delete_calls == 0
    assert balancer.enabled == {"worker1"}
    assert reconciler.journal.slots[str(cloud.workers[0].instance_id)] == "worker1"


def test_floating_address_timeout_is_not_reallocated_after_restart(tmp_path):
    now = datetime(2026, 1, 1, tzinfo=UTC)
    cloud = Cloud([worker(now)])
    metrics, balancer = Metrics(), Balancer()
    first = controller(tmp_path, cloud, metrics, balancer, True)
    first.reconcile(now)
    created = cloud.workers[-1]
    created.address = None
    attempts = []

    def timed_out(worker_id):
        attempts.append(worker_id)
        raise TimeoutError("floating IP outcome unknown")

    cloud.ensure_address = timed_out
    first.reconcile(now + timedelta(seconds=15))
    assert attempts == [created.instance_id]
    restarted = controller(tmp_path, cloud, metrics, balancer, False)
    restarted.reconcile(now + timedelta(seconds=30))
    assert attempts == [created.instance_id]
    assert restarted.journal.operation.state is OperationState.AMBIGUOUS
    created.address = "172.24.4.102"
    restarted.reconcile(now + timedelta(seconds=45))
    assert restarted.journal.operation.state is OperationState.COMPLETED
