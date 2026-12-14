"""Prometheus range observations with per-worker freshness and per-step coverage gates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, cast
from uuid import UUID

import httpx

from .models import ScalingPolicy

_CPU = (
    '100 * (1 - avg by (instance_id) '
    '(rate(node_cpu_seconds_total{job="elasticocr-node",mode="idle"}[1m])))'
)
_CPU_TIMESTAMP = (
    'max by (instance_id) (timestamp(node_cpu_seconds_total{job="elasticocr-node",mode="idle"}))'
)
_READY = 'elasticocr_ready{job="elasticocr-app"}'
_INFLIGHT = 'elasticocr_inflight_requests{job="elasticocr-app"}'
_READY_TIMESTAMP = f"timestamp({_READY})"
_INFLIGHT_TIMESTAMP = f"timestamp({_INFLIGHT})"


@dataclass(frozen=True)
class Observation:
    high: bool
    low: bool
    covered: bool
    ready: frozenset[UUID]
    inflight: dict[UUID, int]
    inflight_sample_at: dict[UUID, float]
    cpu_by_worker: dict[UUID, float]
    coverage: float
    reason: str


class PrometheusMetrics:
    def __init__(self, base_url: str, timeout: int) -> None:
        self.client = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout, trust_env=False)

    def _query(self, endpoint: str, **params: Any) -> list[dict[str, Any]]:
        response = self.client.get(f"/api/v1/{endpoint}", params=params)
        response.raise_for_status()
        body = response.json()
        if body.get("status") != "success" or not isinstance(
            body.get("data", {}).get("result"), list
        ):
            raise ValueError("Prometheus query failed")
        return cast(list[dict[str, Any]], body["data"]["result"])

    @staticmethod
    def _id(series: dict[str, Any]) -> UUID | None:
        label = series.get("metric", {})
        raw = label.get("instance_id") or label.get("worker_id")
        try:
            return UUID(raw) if raw else None
        except (ValueError, TypeError):
            return None

    def observe(self, instance_ids: set[UUID], policy: ScalingPolicy, now: datetime) -> Observation:
        if not instance_ids:
            return Observation(False, False, False, frozenset(), {}, {}, {}, 0, "no active workers")
        end = now.timestamp()
        start = end - policy.low_window
        params = {"start": start, "end": end, "step": 15}
        cpu_series = self._query("query_range", query=_CPU, **params)
        stamp_series = self._query("query_range", query=_CPU_TIMESTAMP, **params)
        ready_series = self._query("query", query=_READY, time=end)
        inflight_series = self._query("query", query=_INFLIGHT, time=end)
        ready_stamps = self._query("query", query=_READY_TIMESTAMP, time=end)
        inflight_stamps = self._query("query", query=_INFLIGHT_TIMESTAMP, time=end)
        cpu: dict[tuple[UUID, float], float] = {}
        timestamps: dict[tuple[UUID, float], float] = {}
        for group, target in ((cpu_series, cpu), (stamp_series, timestamps)):
            for series in group:
                worker_id = self._id(series)
                if worker_id not in instance_ids:
                    continue
                for point, value in series.get("values", []):
                    try:
                        target[worker_id, float(point)] = float(value)
                    except (TypeError, ValueError):
                        continue
        ready: set[UUID] = set()
        inflight: dict[UUID, int] = {}

        def sampled_at(series: list[dict[str, Any]]) -> dict[UUID, float]:
            result = {}
            for item in series:
                worker_id = self._id(item)
                if worker_id in instance_ids:
                    result[worker_id] = float(item["value"][1])
            return result

        ready_times = sampled_at(ready_stamps)
        inflight_times = sampled_at(inflight_stamps)
        for series in ready_series:
            worker_id = self._id(series)
            if worker_id not in instance_ids:
                continue
            value = series["value"][1]
            source = ready_times.get(worker_id, 0)
            if 0 <= end - source <= policy.metric_max_age and float(value) == 1:
                ready.add(worker_id)
        for series in inflight_series:
            worker_id = self._id(series)
            if worker_id not in instance_ids:
                continue
            amount = float(series["value"][1])
            source = inflight_times.get(worker_id, 0)
            if 0 <= end - source <= policy.metric_max_age and amount >= 0 and amount.is_integer():
                inflight[worker_id] = int(amount)
        high = low = True
        coverage = 1.0
        for index in range(policy.low_window // 15 + 1):
            point = start + index * 15
            valid = {
                worker_id: cpu[worker_id, point]
                for worker_id in instance_ids
                if (worker_id, point) in cpu
                and (worker_id, point) in timestamps
                and 0 <= point - timestamps[worker_id, point] <= policy.metric_max_age
                and 0 <= cpu[worker_id, point] <= 100
            }
            fraction = len(valid) / len(instance_ids)
            coverage = min(coverage, fraction)
            if fraction < policy.min_coverage or not valid:
                high = low = False
            else:
                average = sum(valid.values()) / len(valid)
                if point >= end - policy.high_window and average <= policy.high_threshold:
                    high = False
                if average >= policy.low_threshold:
                    low = False
        # Query endpoints return only captured samples. The most recent instant gauges must
        # cover the entire active pool, not just the candidate selected for deletion.
        covered = (
            coverage >= policy.min_coverage
            and ready == instance_ids
            and set(inflight) == instance_ids
        )
        if not covered:
            high = low = False
        latest_cpu = {worker_id: value for (worker_id, point), value in cpu.items() if point == end}
        reason = (
            f"coverage={coverage:.2f} ready={len(ready)}/{len(instance_ids)} "
            f"inflight={len(inflight)}/{len(instance_ids)}"
        )
        return Observation(
            high,
            low,
            covered,
            frozenset(ready),
            inflight,
            inflight_times,
            latest_cpu,
            coverage,
            reason,
        )

    def close(self) -> None:
        self.client.close()
