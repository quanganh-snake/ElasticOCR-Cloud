"""Single-controller, fail-closed scaling with a durable write-ahead operation journal."""

from __future__ import annotations

import json
import logging
import os
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from .cloud_provider import OpenStackProvider
from .config import ControllerConfig
from .load_balancer import HAProxyRuntime
from .metrics_provider import Observation, PrometheusMetrics
from .models import Action, Lifecycle, OperationState, ScalingOperation, Worker

logger = logging.getLogger(__name__)


class Journal:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            if raw.get("version") != 1:
                raise ValueError("unsupported controller journal version")
            self.operation = (
                ScalingOperation.model_validate(raw["operation"]) if raw["operation"] else None
            )
            self.last_completed = (
                datetime.fromisoformat(raw["last_completed"]) if raw["last_completed"] else None
            )
            self.slots: dict[str, str] = raw["slots"]
            if len(set(self.slots.values())) != len(self.slots):
                raise ValueError("duplicate HAProxy slot assignments in journal")
        else:
            self.operation = None
            self.last_completed = None
            self.slots = {}

    def save(self) -> None:
        payload = {
            "version": 1,
            "operation": self.operation.model_dump(mode="json") if self.operation else None,
            "last_completed": self.last_completed.isoformat() if self.last_completed else None,
            "slots": self.slots,
        }
        fd, temporary = tempfile.mkstemp(prefix=".state-", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                if os.name == "posix":
                    os.fchmod(stream.fileno(), 0o600)
                json.dump(payload, stream, separators=(",", ":"))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            if os.name == "posix":
                directory = os.open(self.path.parent, os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)


class Reconciler:
    def __init__(
        self,
        config: ControllerConfig,
        cloud: OpenStackProvider,
        metrics: PrometheusMetrics,
        balancer: HAProxyRuntime,
        journal: Journal,
    ) -> None:
        self.config = config
        self.cloud = cloud
        self.metrics = metrics
        self.balancer = balancer
        self.journal = journal
        self.policy = config.policy.scaling_policy(mutation_enabled=config.mode == "elastic")

    def _event(
        self,
        action: Action,
        reason: str,
        observed: Observation | None = None,
        operation: ScalingOperation | None = None,
    ) -> None:
        logger.info(
            "scaling decision",
            extra={
                "context": {
                    "action": action,
                    "reason": reason,
                    "mode": self.config.mode,
                    "coverage": observed.coverage if observed else None,
                    "cpu_by_worker": {
                        str(key): value for key, value in observed.cpu_by_worker.items()
                    }
                    if observed
                    else {},
                    "high": observed.high if observed else None,
                    "low": observed.low if observed else None,
                    "operation_id": str(operation.operation_id) if operation else None,
                    "target_instance_id": str(operation.target_instance_id)
                    if operation and operation.target_instance_id
                    else None,
                    "state": operation.state if operation else None,
                }
            },
        )

    def _free_slot(self) -> str | None:
        reserved = set(self.journal.slots.values())
        if self.journal.operation and self.journal.operation.slot:
            reserved.add(self.journal.operation.slot)
        return next(
            (
                f"{self.config.load_balancer.slot_prefix}{n}"
                for n in (1, 2, 3)
                if f"{self.config.load_balancer.slot_prefix}{n}" not in reserved
            ),
            None,
        )

    def _sync_backends(self, workers: list[Worker], observed: Observation) -> None:
        by_id = {str(worker.instance_id): worker for worker in workers}
        for worker_id, previous_slot in list(self.journal.slots.items()):
            if worker_id not in by_id:
                self.balancer.drain(previous_slot)
                del self.journal.slots[worker_id]
                self.journal.save()
        target = (
            self.journal.operation.target_instance_id
            if self.journal.operation and self.journal.operation.action is Action.SCALE_IN
            else None
        )
        for worker in workers:
            worker_id = str(worker.instance_id)
            slot = self.journal.slots.get(worker_id)
            if not slot and worker.lifecycle is Lifecycle.ACTIVE and worker.address:
                operation = self.journal.operation
                if (
                    operation
                    and operation.action is Action.SCALE_OUT
                    and operation.state not in (OperationState.COMPLETED, OperationState.FAILED)
                    and worker.operation_id == operation.operation_id
                ):
                    slot = operation.slot
                    if slot in self.journal.slots.values():
                        raise RuntimeError("reserved slot occupied by another worker")
                else:
                    slot = self._free_slot()
                if slot:
                    self.journal.slots[worker_id] = slot
                    self.journal.save()  # reserve before touching the socket
            if not slot:
                continue
            if (
                worker.lifecycle is Lifecycle.ACTIVE
                and worker.address
                and worker.instance_id in observed.ready
                and worker.instance_id != target
            ):
                self.balancer.enable(slot, worker.address)
            else:
                self.balancer.drain(slot)

    def _complete(self, operation: ScalingOperation, now: datetime, observed: Observation) -> None:
        operation.state = OperationState.COMPLETED
        operation.completed_at = now
        self.journal.last_completed = now
        self.journal.save()
        self._event(operation.action, "mutation completed", observed, operation)

    def _resume_out(
        self,
        operation: ScalingOperation,
        workers: list[Worker],
        observed: Observation,
        now: datetime,
    ) -> None:
        matches = self.cloud.find_operation(operation.operation_id)
        if len(matches) != 1:
            self._event(
                Action.BLOCKED,
                "create unresolved: inventory has zero or multiple operation matches; no retry",
                observed,
                operation,
            )
            return
        worker = matches[0]
        if worker.lifecycle is Lifecycle.ERROR:
            operation.state = OperationState.FAILED
            self.journal.save()
            self._event(
                Action.BLOCKED,
                "created worker entered ERROR; operator intervention required",
                observed,
                operation,
            )
            return
        if operation.target_instance_id != worker.instance_id or operation.state in (
            OperationState.PLANNED,
            OperationState.SUBMITTED,
        ):
            operation.target_instance_id = worker.instance_id
            operation.state = OperationState.OBSERVED
            self.journal.save()
        if not worker.address and worker.lifecycle is Lifecycle.ACTIVE:
            if not operation.address_submitted:
                operation.address_submitted = True
                self.journal.save()  # prevent duplicate floating IP allocation on crash/timeout
                try:
                    self.cloud.ensure_address(worker.instance_id)
                except Exception:
                    operation.state = OperationState.AMBIGUOUS
                    self.journal.save()
                    logger.error(
                        "address assignment outcome uncertain",
                        extra={"context": {"operation_id": str(operation.operation_id)}},
                    )
            else:
                self._event(
                    Action.BLOCKED,
                    "address outcome unresolved; no second floating IP allocation",
                    observed,
                    operation,
                )
            return
        if (
            worker.instance_id in observed.ready
            and worker.address
            and worker.lifecycle is Lifecycle.ACTIVE
        ):
            if str(worker.instance_id) not in self.journal.slots:
                slot = operation.slot
                if slot is None or slot in self.journal.slots.values():
                    raise RuntimeError("reserved backend slot unavailable for created worker")
                self.journal.slots[str(worker.instance_id)] = slot
                self.journal.save()
            self.balancer.enable(self.journal.slots[str(worker.instance_id)], worker.address)
            self._complete(operation, now, observed)
        else:
            self._event(Action.BLOCKED, "created worker not yet ready", observed, operation)

    def _resume_in(
        self,
        operation: ScalingOperation,
        workers: list[Worker],
        observed: Observation,
        now: datetime,
    ) -> None:
        target = operation.target_instance_id
        assert target is not None
        worker = next((item for item in workers if item.instance_id == target), None)
        if worker is None:
            slot = self.journal.slots.pop(str(target), None)
            if slot:
                self.balancer.drain(slot)
            self._complete(operation, now, observed)
            return
        if (
            not worker.ownership.managed
            or worker.ownership.pool_id != self.config.pool.id
            or worker.ownership.project_id != self.cloud.project_id
        ):
            raise RuntimeError("scale-in ownership changed; refusing mutation")
        if operation.delete_submitted:
            self._event(
                Action.BLOCKED,
                "delete submitted; waiting for inventory absence without retry",
                observed,
                operation,
            )
            return
        slot = self.journal.slots.get(str(target))
        if not slot:
            raise RuntimeError("scale-in target has no persisted backend assignment")
        self.balancer.drain(slot)
        if operation.drained_at is None:
            operation.drained_at = now
            operation.state = OperationState.OBSERVED
            self.journal.save()
            self._event(
                Action.BLOCKED,
                "backend drained; waiting for fresh zero-inflight sample",
                observed,
                operation,
            )
            return
        if (
            observed.inflight.get(target) != 0
            or observed.inflight_sample_at.get(target, 0) <= operation.drained_at.timestamp()
            or self.balancer.active_sessions(slot) != 0
        ):
            self._event(
                Action.BLOCKED,
                "drain incomplete or fresh inflight metric missing",
                observed,
                operation,
            )
            return
        # Final ownership check in provider immediately before delete; journal precedes API call.
        operation.delete_submitted = True
        operation.submitted_at = now
        operation.state = OperationState.SUBMITTED
        self.journal.save()
        try:
            self.cloud.delete(target)
        except Exception:
            operation.state = OperationState.AMBIGUOUS
            self.journal.save()
            logger.error(
                "delete outcome uncertain",
                extra={"context": {"operation_id": str(operation.operation_id)}},
            )
        else:
            self._event(
                Action.SCALE_IN, "delete submitted; awaiting inventory absence", observed, operation
            )

    def reconcile(self, now: datetime | None = None) -> None:
        now = now or datetime.now(UTC)
        workers = self.cloud.inventory()
        active = {worker.instance_id for worker in workers if worker.lifecycle is Lifecycle.ACTIVE}
        observed = self.metrics.observe(active, self.policy, now)
        # Routing reflects real owned/READY inventory even while VM scaling is observe-only.
        self._sync_backends(workers, observed)
        if self.config.mode != "elastic":
            self._event(
                Action.BLOCKED
                if self.journal.operation
                and self.journal.operation.state
                not in (OperationState.COMPLETED, OperationState.FAILED)
                else Action.NOOP,
                "observe-only; all mutations disabled",
                observed,
                self.journal.operation,
            )
            return
        operation = self.journal.operation
        if operation and operation.state not in (OperationState.COMPLETED, OperationState.FAILED):
            if operation.action is Action.SCALE_OUT:
                self._resume_out(operation, workers, observed, now)
            else:
                self._resume_in(operation, workers, observed, now)
            return
        if operation and operation.state is OperationState.FAILED:
            self._event(
                Action.BLOCKED, "failed operation requires manual resolution", observed, operation
            )
            return
        if len(workers) > self.config.pool.max_workers or any(
            worker.lifecycle is not Lifecycle.ACTIVE for worker in workers
        ):
            self._event(
                Action.BLOCKED, "pool exceeds max or has transitional/error worker", observed
            )
            return
        if self.journal.last_completed and now - self.journal.last_completed < timedelta(
            seconds=self.policy.cooldown
        ):
            self._event(Action.BLOCKED, "cooldown active", observed)
            return
        action = Action.NOOP
        if len(workers) < self.config.pool.min_workers:
            action = Action.SCALE_OUT  # bootstrap has no CPU samples yet
        elif observed.covered and observed.high and len(workers) < self.config.pool.max_workers:
            action = Action.SCALE_OUT
        elif observed.covered and observed.low and len(workers) > self.config.pool.min_workers:
            action = Action.SCALE_IN
        if action is Action.NOOP:
            self._event(
                action,
                "threshold/coverage/limits do not permit mutation: " + observed.reason,
                observed,
            )
            return
        slot = self._free_slot() if action is Action.SCALE_OUT else None
        candidate = (
            max(
                (
                    worker
                    for worker in workers
                    if worker.instance_id in observed.ready
                    and str(worker.instance_id) in self.journal.slots
                ),
                key=lambda worker: worker.created_at,
                default=None,
            )
            if action is Action.SCALE_IN
            else None
        )
        if (action is Action.SCALE_OUT and not slot) or (
            action is Action.SCALE_IN and not candidate
        ):
            self._event(
                Action.BLOCKED, "no available slot or owned ready scale-in candidate", observed
            )
            return
        reason = json.dumps(
            {
                "metric": observed.reason,
                "cpu_by_worker": {
                    str(worker_id): value for worker_id, value in observed.cpu_by_worker.items()
                },
                "high": observed.high,
                "low": observed.low,
                "high_threshold": self.policy.high_threshold,
                "low_threshold": self.policy.low_threshold,
                "high_window": self.policy.high_window,
                "low_window": self.policy.low_window,
                "sampled_at": now.isoformat(),
            },
            separators=(",", ":"),
        )
        operation = ScalingOperation(
            operation_id=uuid4(),
            action=action,
            reason=reason,
            target_instance_id=candidate.instance_id if candidate else None,
            slot=slot,
            planned_at=now,
        )
        self.journal.operation = operation
        self.journal.save()
        self._event(action, "planned single-worker mutation", observed, operation)
        if action is Action.SCALE_OUT:
            operation.state = OperationState.SUBMITTED
            operation.submitted_at = now
            self.journal.save()
            try:
                self.cloud.create(operation.operation_id, slot or "")
            except Exception:
                operation.state = OperationState.AMBIGUOUS
                self.journal.save()
                logger.error(
                    "create outcome uncertain",
                    extra={"context": {"operation_id": str(operation.operation_id)}},
                )
        else:
            self._resume_in(operation, workers, observed, now)
