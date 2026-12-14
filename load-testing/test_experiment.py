"""Regression tests for real-result classification and comparable run manifests."""

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "summarize-experiment.py"
SPEC = importlib.util.spec_from_file_location("experiment_summary", SCRIPT)
assert SPEC and SPEC.loader
summary = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(summary)


def run(tmp_path: Path, name: str, mode: str, *, sha: str = "same", policy_mode: str) -> Path:
    folder = tmp_path / name
    folder.mkdir()
    (folder / "results.jtl").write_text(
        "timeStamp,elapsed,success,responseCode\n"
        "1000,100,true,200\n"
        "2000,400,false,429\n"
        "3000,200,false,504\n"
        "4000,300,true,200\n",
        encoding="utf-8",
    )
    (folder / "metrics.json").write_text(
        json.dumps(
            {
                "queries": {
                    "worker_cpu_percent": {"series": [{"values": [[1, "71"], [2, "80"]]}]},
                    "worker_ram_percent": {"series": [{"values": [[1, "53"]]}]},
                    "ready_workers": {"series": [{"values": [[1, "1"], [2, "2"]]}]},
                }
            }
        ),
        encoding="utf-8",
    )
    (folder / "events.jsonl").write_text(
        '{"action":"scale_out","operation_id":"op1","timestamp":"real-timestamp"}\n',
        encoding="utf-8",
    )
    manifest = {
        "run_id": name,
        "mode": mode,
        "fixture": {"sha256": sha},
        "load_profile": {"threads": 4},
        "deployment": {"commit": "abc", "policy": {"high_threshold": 80, "mode": policy_mode}},
        "artifacts": {"jtl": "results.jtl", "metrics": "metrics.json", "events": "events.jsonl"},
    }
    path = folder / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_counts_failures_and_uses_observed_samples(tmp_path: Path) -> None:
    fixed = run(tmp_path, "fixed", "fixed", policy_mode="observe")
    elastic = run(tmp_path, "elastic", "elastic", policy_mode="elastic")
    result = summary.compare(fixed, elastic)
    assert result["comparison_valid"] is True
    measured = result["elastic"]
    assert measured["attempts"] == 4
    assert measured["successes"] == 2
    assert measured["error_rate"] == 0.5
    assert measured["errors_by_response_code"] == {"429": 1, "504": 1}
    assert measured["p95_success_latency_ms"] == 290
    assert measured["ready_worker_max"] == 2
    assert measured["worker_cpu_peak_percent"] == 80
    assert measured["scaling_events"][0]["operation_id"] == "op1"


def test_refuses_different_fixture(tmp_path: Path) -> None:
    fixed = run(tmp_path, "fixed", "fixed", policy_mode="observe")
    elastic = run(tmp_path, "elastic", "elastic", sha="different", policy_mode="elastic")
    with pytest.raises(ValueError, match="fixture differs"):
        summary.compare(fixed, elastic)
