"""Validate a real benchmark bundle before summary or publication."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import jsonschema

SCHEMA = Path(__file__).parents[1] / "docs/experiment-run.schema.json"
SECRET_KEY = re.compile(r"password|token|secret|credential|private.key|authorization", re.I)
SECRET_VALUE = re.compile(r"(?i)\b(?:password|token|secret|api[_-]?key)\s*[:=]\s*\S+")


def _within(base: Path, name: str) -> Path:
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"artifact path must stay inside run directory: {name}")
    path = (base / relative).resolve()
    if not path.is_relative_to(base.resolve()):
        raise ValueError(f"artifact symlink escapes run directory: {name}")
    if not path.is_file() or not path.stat().st_size:
        raise ValueError(f"required artifact is missing or empty: {name}")
    return path


def _reject_secret_keys(value: Any) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if SECRET_KEY.search(key):
                raise ValueError(f"manifest contains credential field: {key}")
            _reject_secret_keys(child)
    elif isinstance(value, list):
        for item in value:
            _reject_secret_keys(item)
    elif isinstance(value, str) and SECRET_VALUE.search(value):
        raise ValueError("manifest may contain a credential value")


def validate_manifest(path: Path) -> dict[str, Any]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    jsonschema.validate(manifest, schema)
    _reject_secret_keys(manifest)
    base = path.parent
    fixture = _within(base, manifest["fixture"]["path"])
    if hashlib.sha256(fixture.read_bytes()).hexdigest() != manifest["fixture"]["sha256"]:
        raise ValueError("fixture SHA256 does not match manifest")
    for name in manifest["artifacts"].values():
        artifact = _within(base, name)
        if SECRET_VALUE.search(artifact.read_text(encoding="utf-8-sig")):
            raise ValueError(f"artifact may contain a credential: {name}")
    jtl = _within(base, manifest["artifacts"]["jtl"])
    with jtl.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"timeStamp", "elapsed", "success", "responseCode"} <= set(
            reader.fieldnames or []
        ) or "responseData" in (reader.fieldnames or []):
            raise ValueError("JTL lacks required outcomes or contains document response data")
        if next(reader, None) is None:
            raise ValueError("JTL has no request rows")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    manifest = validate_manifest(args.manifest)
    print(f"Experiment artifact bundle valid: {manifest['run_id']}")


if __name__ == "__main__":
    main()
