"""Prometheus metrics scoped to an individual worker."""

from __future__ import annotations

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram


class WorkerMetrics:
    def __init__(self, worker_id: str, registry: CollectorRegistry | None = None) -> None:
        self.registry = registry or CollectorRegistry()
        labels = ["worker_id"]
        self._label_values = {"worker_id": worker_id}
        self.requests = Counter(
            "elasticocr_requests_total",
            "OCR requests by terminal outcome",
            [*labels, "outcome"],
            registry=self.registry,
        )
        self.duration = Histogram(
            "elasticocr_request_duration_seconds",
            "OCR processing time",
            labels,
            registry=self.registry,
            buckets=(0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 60),
        )
        self.inflight = Gauge(
            "elasticocr_inflight_requests",
            "Requests currently processing",
            labels,
            registry=self.registry,
        )
        self.readiness = Gauge(
            "elasticocr_ready",
            "One when the worker accepts new requests",
            labels,
            registry=self.registry,
        )
        self.set_inflight(0)
        self.set_ready(True)

    def set_inflight(self, value: int) -> None:
        self.inflight.labels(**self._label_values).set(value)

    def set_ready(self, ready: bool) -> None:
        self.readiness.labels(**self._label_values).set(1 if ready else 0)

    def observe(self, outcome: str, duration_seconds: float) -> None:
        self.requests.labels(**self._label_values, outcome=outcome).inc()
        self.duration.labels(**self._label_values).observe(duration_seconds)
