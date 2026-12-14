import json
from pathlib import Path

import jsonschema
import yaml

ROOT = Path(__file__).parents[2]
CONTRACT = ROOT / "specs/001-elasticocr-cloud-mvp/contracts/controller-config.schema.json"
EXAMPLE = ROOT / "configs/controller.example.yaml"


def test_controller_example_matches_schema() -> None:
    schema = json.loads(CONTRACT.read_text(encoding="utf-8"))
    example = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(
        example
    )


def test_controller_example_cross_field_invariants() -> None:
    example = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    assert example["pool"]["min_workers"] <= example["pool"]["max_workers"]
    assert example["policy"]["low_cpu_percent"] < example["policy"]["high_cpu_percent"]
    assert example["policy"]["high_window_seconds"] <= example["policy"]["low_window_seconds"]
