#!/usr/bin/env python3
"""Export raw Prometheus range responses for an experiment; never synthesize samples."""

import argparse
import json
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

QUERIES = {
    "ready_workers": 'sum(elasticocr_ready{job="elasticocr-app"})',
    "worker_inflight": 'sum(elasticocr_inflight_requests{job="elasticocr-app"})',
    "worker_cpu_percent": (
        "100 * (1 - avg by (instance_id) "
        '(rate(node_cpu_seconds_total{job="elasticocr-node",mode="idle"}[2m])))'
    ),
    "worker_ram_percent": (
        '100 * (1 - node_memory_MemAvailable_bytes{job="elasticocr-node"} '
        '/ node_memory_MemTotal_bytes{job="elasticocr-node"})'
    ),
    "request_rate": (
        'sum by (outcome) (rate(elasticocr_requests_total{job="elasticocr-app"}[2m]))'
    ),
}


def utc_timestamp(value: str) -> float:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamps must include a timezone")
    return parsed.timestamp()


def export(base_url: str, start: float, end: float, step: int) -> dict:
    if start >= end or step <= 0:
        raise ValueError("end must follow start and step must be positive")
    records = {}
    for name, query in QUERIES.items():
        params = urllib.parse.urlencode({"query": query, "start": start, "end": end, "step": step})
        url = f"{base_url.rstrip('/')}/api/v1/query_range?{params}"
        with urllib.request.urlopen(url, timeout=30) as response:  # noqa: S310
            payload = json.load(response)
        if (
            payload.get("status") != "success"
            or payload.get("data", {}).get("resultType") != "matrix"
        ):
            raise ValueError(f"Prometheus query failed for {name}: {payload}")
        records[name] = {"query": query, "series": payload["data"]["result"]}
    return {
        "source": base_url,
        "start": start,
        "end": end,
        "step_seconds": step,
        "queries": records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--prometheus", required=True, help="Prometheus URL reachable from this machine"
    )
    parser.add_argument("--start", required=True, help="ISO 8601 time with timezone")
    parser.add_argument("--end", required=True, help="ISO 8601 time with timezone")
    parser.add_argument("--step", type=int, default=15)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = export(args.prometheus, utc_timestamp(args.start), utc_timestamp(args.end), args.step)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
