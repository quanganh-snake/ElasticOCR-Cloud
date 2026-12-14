from datetime import UTC, datetime
from uuid import uuid4

from elasticocr_controller.metrics_provider import PrometheusMetrics
from elasticocr_controller.models import ScalingPolicy


def policy(**overrides):
    fields = dict(
        high_threshold=80,
        low_threshold=20,
        high_window=30,
        low_window=60,
        cooldown=180,
        metric_max_age=30,
        min_coverage=1,
        mutation_enabled=True,
    )
    fields.update(overrides)
    return ScalingPolicy(**fields)


class FixedPrometheus(PrometheusMetrics):
    def __init__(self, series):
        self.series = series

    def _query(self, endpoint, **params):
        return self.series[(endpoint, params["query"])]


def samples(worker_id, now, cpu=90, stamps_age=0, missing_step=None, inflight=0):
    from elasticocr_controller import metrics_provider as mp

    points = [[now - 60 + step, str(cpu)] for step in (0, 15, 30, 45, 60) if step != missing_step]
    timestamps = [[point, str(point - stamps_age)] for point, _ in points]
    metric = {"instance_id": str(worker_id)}
    return {
        ("query_range", mp._CPU): [{"metric": metric, "values": points}],
        ("query_range", mp._CPU_TIMESTAMP): [{"metric": metric, "values": timestamps}],
        ("query", mp._READY): [{"metric": metric, "value": [now, "1"]}],
        ("query", mp._INFLIGHT): [{"metric": metric, "value": [now, str(inflight)]}],
        ("query", mp._READY_TIMESTAMP): [{"metric": metric, "value": [now, str(now - stamps_age)]}],
        ("query", mp._INFLIGHT_TIMESTAMP): [
            {"metric": metric, "value": [now, str(now - stamps_age)]}
        ],
    }


def test_full_high_and_low_windows_with_fresh_complete_coverage():
    from elasticocr_controller import metrics_provider as mp

    worker = uuid4()
    now = datetime(2026, 1, 1, tzinfo=UTC)
    high = samples(worker, now.timestamp())
    # Query key must distinguish CPU and timestamp queries even though both contain the same metric.
    provider = FixedPrometheus(high)
    result = provider.observe({worker}, policy(), now)
    assert result.high and not result.low and result.covered
    high[("query_range", mp._CPU)][0]["values"][-1][1] = "20"
    assert not provider.observe({worker}, policy(), now).high
    low = samples(worker, now.timestamp(), cpu=10)
    assert FixedPrometheus(low).observe({worker}, policy(), now).low
    low[("query_range", mp._CPU)][0]["values"][1][1] = "21"
    assert not FixedPrometheus(low).observe({worker}, policy(), now).low


def test_stale_missing_and_partial_samples_fail_closed():
    worker = uuid4()
    now = datetime(2026, 1, 1, tzinfo=UTC)
    for kwargs in ({"stamps_age": 31}, {"missing_step": 30}):
        observation = FixedPrometheus(samples(worker, now.timestamp(), **kwargs)).observe(
            {worker}, policy(), now
        )
        assert not observation.covered or not observation.high
