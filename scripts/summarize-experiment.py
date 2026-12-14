#!/usr/bin/env python3
"""Summarize measured JMeter/Prometheus artifacts; reject mismatched comparisons."""

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path


def percentile(values: list[float], percent: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = (len(ordered) - 1) * percent
    low = math.floor(rank)
    return round(ordered[low] + (ordered[math.ceil(rank)] - ordered[low]) * (rank - low), 2)


def series_values(metrics: dict, name: str) -> list[float]:
    records = metrics["queries"][name]["series"]
    return [
        float(value)
        for record in records
        for _, value in record["values"]
        if math.isfinite(float(value))
    ]


def summarize(path: Path) -> tuple[dict, dict]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    base = path.parent
    jtl = base / manifest["artifacts"]["jtl"]
    metrics_file = base / manifest["artifacts"]["metrics"]
    events_file = base / manifest["artifacts"]["events"]
    metrics = json.loads(metrics_file.read_text(encoding="utf-8"))
    with jtl.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"timeStamp", "elapsed", "success", "responseCode"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"JTL must be CSV with columns {sorted(required)}")
        rows = list(reader)
    if not rows:
        raise ValueError(f"no JMeter samples in {jtl}")
    times = [int(row["timeStamp"]) for row in rows]
    elapsed = [float(row["elapsed"]) for row in rows]
    span = (max(t + e for t, e in zip(times, elapsed, strict=True)) - min(times)) / 1000
    if span <= 0:
        raise ValueError("invalid sample timestamps")
    successes = [
        e
        for row, e in zip(rows, elapsed, strict=True)
        if row["success"].lower() == "true" and row["responseCode"] == "200"
    ]
    errors = Counter(
        row["responseCode"]
        for row in rows
        if row["success"].lower() != "true" or row["responseCode"] != "200"
    )
    timeline = []
    for line in events_file.read_text(encoding="utf-8").splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict) and (
            record.get("action") in {"scale_out", "scale_in"} or record.get("operation_id")
        ):
            timeline.append(record)
    cpu = series_values(metrics, "worker_cpu_percent")
    ram = series_values(metrics, "worker_ram_percent")
    ready = series_values(metrics, "ready_workers")
    summary = {
        "run_id": manifest["run_id"],
        "mode": manifest["mode"],
        "attempts": len(rows),
        "successes": len(successes),
        "offered_requests_per_second": round(len(rows) / span, 3),
        "successful_requests_per_second": round(len(successes) / span, 3),
        "p95_success_latency_ms": percentile(successes, 0.95),
        "error_rate": round((len(rows) - len(successes)) / len(rows), 4),
        "errors_by_response_code": dict(sorted(errors.items())),
        "sample_window_seconds": round(span, 3),
        "worker_cpu_peak_percent": max(cpu, default=None),
        "worker_ram_peak_percent": max(ram, default=None),
        "ready_worker_min": min(ready, default=None),
        "ready_worker_max": max(ready, default=None),
        "scaling_events": timeline,
        "evidence_gaps": [
            name
            for name, values in (
                ("worker_cpu_percent", cpu),
                ("worker_ram_percent", ram),
                ("ready_workers", ready),
                ("scaling_events", timeline),
            )
            if not values
        ],
    }
    return manifest, summary


def compare(fixed: Path, elastic: Path) -> dict:
    first, fixed_summary = summarize(fixed)
    second, elastic_summary = summarize(elastic)
    if first["mode"] != "fixed" or second["mode"] != "elastic":
        raise ValueError("inputs must be fixed manifest, then elastic manifest")
    for field in ("fixture", "load_profile"):
        if first[field] != second[field]:
            raise ValueError(f"{field} differs between runs; comparison is invalid")
    # Mutation mode changes by design; all other deployment settings must match.
    fixed_deployment = dict(first["deployment"])
    elastic_deployment = dict(second["deployment"])
    for deployment in (fixed_deployment, elastic_deployment):
        policy = dict(deployment["policy"])
        for key in ("mode", "mutation_enabled"):
            policy.pop(key, None)
        deployment["policy"] = policy
    if fixed_deployment != elastic_deployment:
        raise ValueError("deployment differs between runs; comparison is invalid")
    return {"comparison_valid": True, "fixed": fixed_summary, "elastic": elastic_summary}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixed", type=Path, help="fixed run manifest.json")
    parser.add_argument("elastic", type=Path, help="elastic run manifest.json")
    parser.add_argument("--output", type=Path, help="optional JSON report path")
    args = parser.parse_args()
    report = compare(args.fixed, args.elastic)
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
