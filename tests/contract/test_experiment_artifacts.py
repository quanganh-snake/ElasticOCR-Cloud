"""Benchmark bundles must be complete, comparable and credential-free before publication."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
SPEC = importlib.util.spec_from_file_location(
    "artifact_validation", ROOT / "scripts/validate-experiment-artifacts.py"
)
assert SPEC and SPEC.loader
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)


def bundle(tmp_path: Path) -> Path:
    fixture = tmp_path / "fixture.png"
    fixture.write_bytes((ROOT / "tests/fixtures/elasticocr-vie-eng.png").read_bytes())
    (tmp_path / "results.jtl").write_text(
        "timeStamp,elapsed,success,responseCode\n"
        "1000,200,true,200\n2000,300,false,429\n",
        encoding="utf-8",
    )
    (tmp_path / "metrics.json").write_text('{"queries": {}}', encoding="utf-8")
    (tmp_path / "events.jsonl").write_text('{"action": "scale_out"}\n', encoding="utf-8")
    manifest = {
        "run_id": "run-safe",
        "mode": "elastic",
        "fixture": {
            "path": "fixture.png",
            "sha256": hashlib.sha256(fixture.read_bytes()).hexdigest(),
            "mime": "image/png",
            "language": "vie",
        },
        "load_profile": {
            "threads": 4,
            "ramp_seconds": 10,
            "duration_seconds": 180,
            "connect_timeout_ms": 5000,
            "response_timeout_ms": 75000,
            "host": "127.0.0.1",
            "port": 8080,
        },
        "deployment": {
            "commit": "92e864aa",
            "image_checksum": "a" * 64,
            "policy": {"high_threshold": 80},
            "worker_limit": 3,
            "environment": "lab-amd64",
        },
        "artifacts": {"jtl": "results.jtl", "metrics": "metrics.json", "events": "events.jsonl"},
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_valid_bundle_and_corrupt_fixture(tmp_path: Path) -> None:
    manifest = bundle(tmp_path)
    assert validator.validate_manifest(manifest)["run_id"] == "run-safe"
    (tmp_path / "fixture.png").write_bytes(b"corrupted")
    with pytest.raises(ValueError, match="SHA256"):
        validator.validate_manifest(manifest)


def test_missing_and_escaping_artifacts_fail_closed(tmp_path: Path) -> None:
    manifest = bundle(tmp_path)
    (tmp_path / "events.jsonl").unlink()
    with pytest.raises(ValueError, match="missing or empty"):
        validator.validate_manifest(manifest)
    data = json.loads(manifest.read_text())
    data["artifacts"]["events"] = "../foreign/events.jsonl"
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="inside run directory"):
        validator.validate_manifest(manifest)


def test_credentials_and_document_response_data_are_rejected(tmp_path: Path) -> None:
    manifest = bundle(tmp_path)
    data = json.loads(manifest.read_text())
    data["deployment"]["cloud_password"] = "example credential"  # noqa: S105 - rejected input
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="credential field"):
        validator.validate_manifest(manifest)
    data["deployment"].pop("cloud_password")
    manifest.write_text(json.dumps(data))
    (tmp_path / "results.jtl").write_text(
        "timeStamp,elapsed,success,responseCode,responseData\n"
        "1000,200,true,200,private text\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="document response data"):
        validator.validate_manifest(manifest)
