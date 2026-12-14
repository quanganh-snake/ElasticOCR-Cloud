"""Controller inventory, policy and operation models."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class Lifecycle(StrEnum):
    BUILDING = "building"
    ACTIVE = "active"
    DRAINING = "draining"
    DELETING = "deleting"
    ERROR = "error"


class Readiness(StrEnum):
    UNKNOWN = "unknown"
    NOT_READY = "not_ready"
    READY = "ready"
    UNHEALTHY = "unhealthy"


class Ownership(BaseModel):
    project_id: str = Field(min_length=1)
    pool_id: str = Field(min_length=1)
    managed: bool


class Worker(BaseModel):
    instance_id: UUID
    operation_id: UUID | None = None
    name: str = Field(min_length=1)
    address: str | None = None
    ownership: Ownership
    lifecycle: Lifecycle
    readiness: Readiness = Readiness.UNKNOWN
    inflight: int = Field(default=0, ge=0)
    cpu_percent: float | None = Field(default=None, ge=0, le=100)
    ram_percent: float | None = Field(default=None, ge=0, le=100)
    metric_timestamp: datetime | None = None
    created_at: datetime
    ready_at: datetime | None = None

    @property
    def backend_eligible(self) -> bool:
        return bool(
            self.address
            and self.lifecycle is Lifecycle.ACTIVE
            and self.readiness is Readiness.READY
        )

    @property
    def scale_in_safe(self) -> bool:
        return bool(
            self.ownership.managed
            and self.lifecycle in {Lifecycle.ACTIVE, Lifecycle.DRAINING}
            and self.inflight == 0
        )


class WorkerPool(BaseModel):
    pool_id: str = Field(min_length=1)
    min_workers: int = Field(ge=1, le=3)
    max_workers: int = Field(ge=1, le=3)
    desired: int = Field(ge=0, le=3)
    current: int = Field(ge=0)
    ready: int = Field(ge=0)
    image: str = Field(min_length=1)
    flavor: str = Field(min_length=1)
    network: str = Field(min_length=1)
    security_group: str = Field(min_length=1)
    key_name: str = Field(min_length=1)
    proxy_url: str | None = None

    @model_validator(mode="after")
    def validate_limits(self) -> WorkerPool:
        if (
            self.min_workers > self.max_workers
            or not self.min_workers <= self.desired <= self.max_workers
        ):
            raise ValueError("pool limits require min <= desired <= max")
        if self.current > self.max_workers or self.ready > self.current:
            raise ValueError("inventory exceeds pool maximum or ready count exceeds inventory")
        return self


class ScalingPolicy(BaseModel):
    high_threshold: float = Field(gt=0, le=100)
    low_threshold: float = Field(ge=0, lt=100)
    high_window: int = Field(gt=0)
    low_window: int = Field(gt=0)
    cooldown: int = Field(gt=0)
    metric_max_age: int = Field(gt=0)
    min_coverage: float = Field(gt=0, le=1)
    mutation_enabled: bool = False

    @model_validator(mode="after")
    def validate_thresholds(self) -> ScalingPolicy:
        if self.low_threshold >= self.high_threshold or self.low_window < self.high_window:
            raise ValueError(
                "low threshold must be below high; low window must be at least high window"
            )
        return self


class Action(StrEnum):
    SCALE_OUT = "scale_out"
    SCALE_IN = "scale_in"
    NOOP = "noop"
    BLOCKED = "blocked"


class OperationState(StrEnum):
    PLANNED = "planned"
    SUBMITTED = "submitted"
    OBSERVED = "observed"
    COMPLETED = "completed"
    FAILED = "failed"
    AMBIGUOUS = "ambiguous"


class ScalingOperation(BaseModel):
    operation_id: UUID
    action: Action
    reason: str
    state: OperationState = OperationState.PLANNED
    target_instance_id: UUID | None = None
    planned_at: datetime
    submitted_at: datetime | None = None
    completed_at: datetime | None = None
    drained_at: datetime | None = None
    slot: str | None = None
    address_submitted: bool = False
    delete_submitted: bool = False

    @model_validator(mode="after")
    def validate_target(self) -> ScalingOperation:
        if self.action is Action.SCALE_IN and self.target_instance_id is None:
            raise ValueError("scale-in requires a target instance")
        return self
