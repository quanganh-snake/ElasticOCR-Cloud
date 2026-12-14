from elasticocr_worker.metrics import WorkerMetrics
from prometheus_client import generate_latest


def test_metrics_include_worker_identity_and_outcome() -> None:
    metrics = WorkerMetrics("worker-123")
    metrics.set_ready(True)
    metrics.set_inflight(2)
    metrics.observe("succeeded", 0.25)
    output = generate_latest(metrics.registry).decode()
    assert 'worker_id="worker-123"' in output
    assert 'outcome="succeeded"' in output
    assert "elasticocr_inflight_requests" in output
    assert "elasticocr_ready" in output


def test_metrics_can_mark_worker_not_ready() -> None:
    metrics = WorkerMetrics("worker-draining")
    metrics.set_ready(False)
    output = generate_latest(metrics.registry).decode()
    assert 'elasticocr_ready{worker_id="worker-draining"} 0.0' in output
