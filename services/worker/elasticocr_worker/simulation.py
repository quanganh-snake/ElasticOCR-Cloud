"""Demo-only Nova lifecycle timeline; never connects to OpenStack or changes real VMs."""

from __future__ import annotations

import time
from collections.abc import Callable
from uuid import UUID, uuid4

TRIGGER_BYTES = 1024 * 1024
SESSION_TTL_SECONDS = 120


class ScalingSimulation:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self.clock = clock

    def start(self, image_bytes: int) -> dict[str, object]:
        if image_bytes < TRIGGER_BYTES:
            return {
                "triggered": False,
                "threshold_bytes": TRIGGER_BYTES,
                "message": "Below the demo threshold; no simulated Nova request.",
            }
        session_id = f"{int(self.clock() * 1000)}-{uuid4().hex}"
        return self.snapshot(session_id)

    def snapshot(self, session_id: str) -> dict[str, object]:
        try:
            started_ms, raw_id = session_id.split("-", 1)
            if len(started_ms) != 13 or len(raw_id) != 32:
                raise ValueError("Invalid demo ID")
            started_at = int(started_ms) / 1000
            vm_id = str(UUID(hex=raw_id))
            elapsed = self.clock() - started_at
            if elapsed < -5 or elapsed >= SESSION_TTL_SECONDS:
                raise ValueError("Expired demo ID")
        except (ValueError, TypeError) as exc:
            raise KeyError(session_id) from exc
        elapsed = max(0, elapsed)
        events: list[dict[str, object]] = [
            {
                "at_second": 0,
                "api": "POST /compute/v2.1/servers",
                "detail": "Simulated Nova create requested for a second OCR worker (BUILD).",
            }
        ]
        workers = 1
        vm_state = "BUILD"
        if elapsed >= 2:
            events.append(
                {
                    "at_second": 2,
                    "api": f"GET /compute/v2.1/servers/{vm_id}",
                    "detail": "Simulated VM ACTIVE and worker READY; capacity is now 2 workers.",
                }
            )
            workers = 2
            vm_state = "ACTIVE"
        if elapsed >= 5:
            events.append(
                {
                    "at_second": 5,
                    "api": f"DELETE /compute/v2.1/servers/{vm_id}",
                    "detail": "Simulated idle cooldown and drain; Nova delete requested.",
                }
            )
            workers = 1
            vm_state = "DELETING"
        if elapsed >= 7:
            events.append(
                {
                    "at_second": 7,
                    "api": f"GET /compute/v2.1/servers/{vm_id}",
                    "detail": "Simulated VM absent; pool returned to 1 worker.",
                }
            )
            vm_state = "DELETED"
        return {
            "triggered": True,
            "simulation_id": session_id,
            "vm_id": vm_id,
            "threshold_bytes": TRIGGER_BYTES,
            "ready_workers": workers,
            "vm_state": vm_state,
            "complete": vm_state == "DELETED",
            "events": events,
        }
