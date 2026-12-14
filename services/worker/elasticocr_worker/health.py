"""Worker readiness, drain, and in-flight state."""

from __future__ import annotations

from threading import Lock


class HealthState:
    def __init__(self, worker_id: str) -> None:
        self.worker_id = worker_id
        self._inflight = 0
        self._healthy = True
        self._draining = False
        self._lock = Lock()

    @property
    def inflight(self) -> int:
        with self._lock:
            return self._inflight

    @property
    def healthy(self) -> bool:
        with self._lock:
            return self._healthy

    @property
    def ready(self) -> bool:
        with self._lock:
            return self._healthy and not self._draining

    def begin_request(self) -> None:
        with self._lock:
            if not self._healthy or self._draining:
                raise RuntimeError("worker is not ready")
            self._inflight += 1

    def end_request(self) -> None:
        with self._lock:
            self._inflight = max(0, self._inflight - 1)

    def set_draining(self, draining: bool = True) -> None:
        with self._lock:
            self._draining = draining

    def set_healthy(self, healthy: bool) -> None:
        with self._lock:
            self._healthy = healthy
