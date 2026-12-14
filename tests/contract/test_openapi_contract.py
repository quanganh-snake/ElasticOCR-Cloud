from pathlib import Path

import yaml

ROOT = Path(__file__).parents[2]
CONTRACT = ROOT / "specs/001-elasticocr-cloud-mvp/contracts/openapi.yaml"


def test_openapi_contract_is_parseable_and_complete() -> None:
    document = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    assert document["openapi"] == "3.1.0"
    assert {"/healthz", "/readyz", "/api/ocr"} <= document["paths"].keys()
    responses = document["paths"]["/api/ocr"]["post"]["responses"]
    assert {"200", "400", "413", "429", "504"} <= responses.keys()


def test_ocr_result_requires_traceability_fields() -> None:
    document = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    required = set(document["components"]["schemas"]["OCRResult"]["required"])
    assert {"request_id", "worker_id", "duration_ms", "text"} <= required
