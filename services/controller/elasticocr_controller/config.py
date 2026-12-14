"""Load the documented controller YAML; OpenStack credentials remain in clouds.yaml/env."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path, PurePosixPath
from typing import Any, Literal

import yaml
from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, model_validator

from .models import ScalingPolicy

_ENV_REF = re.compile(r"\$\{([A-Z][A-Z0-9_]*)\}")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PoolConfig(StrictModel):
    id: str = Field(min_length=1)
    min_workers: int = Field(ge=1, le=3)
    max_workers: int = Field(ge=1, le=3)
    image: str = Field(min_length=1)
    flavor: str = Field(min_length=1)
    network: str = Field(min_length=1)
    security_group: str = Field(min_length=1)
    key_name: str = Field(min_length=1)
    proxy_url: AnyHttpUrl | None = None

    @model_validator(mode="after")
    def validate_range(self) -> PoolConfig:
        if self.min_workers > self.max_workers:
            raise ValueError("min_workers must not exceed max_workers")
        if self.proxy_url and (self.proxy_url.username or self.proxy_url.password):
            raise ValueError("proxy_url cannot contain credentials")
        return self


class PolicyConfig(StrictModel):
    high_cpu_percent: float = Field(gt=0, le=100)
    low_cpu_percent: float = Field(ge=0, lt=100)
    high_window_seconds: int = Field(gt=0)
    low_window_seconds: int = Field(gt=0)
    cooldown_seconds: int = Field(gt=0)
    max_metric_age_seconds: int = Field(gt=0)
    min_coverage: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def validate_order(self) -> PolicyConfig:
        if self.low_cpu_percent >= self.high_cpu_percent:
            raise ValueError("low CPU threshold must be below high threshold")
        if self.low_window_seconds < self.high_window_seconds:
            raise ValueError("low window must be at least high window")
        return self

    def scaling_policy(self, *, mutation_enabled: bool) -> ScalingPolicy:
        return ScalingPolicy(
            high_threshold=self.high_cpu_percent,
            low_threshold=self.low_cpu_percent,
            high_window=self.high_window_seconds,
            low_window=self.low_window_seconds,
            cooldown=self.cooldown_seconds,
            metric_max_age=self.max_metric_age_seconds,
            min_coverage=self.min_coverage,
            mutation_enabled=mutation_enabled,
        )


class MetricsConfig(StrictModel):
    base_url: AnyHttpUrl
    query_timeout_seconds: int = Field(gt=0)


class LoadBalancerConfig(StrictModel):
    runtime_socket: str = Field(min_length=1)
    backend: str = Field(pattern=r"^[A-Za-z0-9_-]+$")
    slot_prefix: str = Field(pattern=r"^[A-Za-z0-9_-]+$")

    @model_validator(mode="after")
    def validate_socket(self) -> LoadBalancerConfig:
        if not PurePosixPath(self.runtime_socket).is_absolute():
            raise ValueError("runtime_socket must be absolute")
        return self


class ControllerConfig(StrictModel):
    mode: Literal["observe", "elastic"]
    pool: PoolConfig
    policy: PolicyConfig
    metrics: MetricsConfig
    load_balancer: LoadBalancerConfig


def _expand(value: Any, environment: Mapping[str, str]) -> Any:
    if isinstance(value, str):

        def replace(match: re.Match[str]) -> str:
            name = match.group(1)
            if not environment.get(name):
                raise ValueError(f"missing environment reference: {name}")
            return environment[name]

        return _ENV_REF.sub(replace, value)
    if isinstance(value, dict):
        return {key: _expand(item, environment) for key, item in value.items()}
    if isinstance(value, list):
        return [_expand(item, environment) for item in value]
    return value


def load_config(path: str | Path, environment: Mapping[str, str] | None = None) -> ControllerConfig:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("controller configuration must be a YAML mapping")
    return ControllerConfig.model_validate(
        _expand(raw, os.environ if environment is None else environment)
    )
