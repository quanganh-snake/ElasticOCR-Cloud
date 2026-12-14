import pytest
from elasticocr_worker.main import create_app
from elasticocr_worker.ocr_service import BusyError, OCRResult, OCRTimeoutError
from elasticocr_worker.settings import Settings
from fastapi.testclient import TestClient


class FakeOCRService:
    async def process(
        self,
        *,
        content: bytes,
        filename: str,
        content_type: str,
        language: str,
        request_id: str,
    ) -> OCRResult:
        return OCRResult(text="ElasticOCR Xin chao Hello", duration_ms=5)


def _client() -> TestClient:
    settings = Settings(
        worker_id="worker-test",
        max_file_bytes=128,
        max_concurrency=1,
        ocr_timeout_seconds=1,
        languages="vie,eng",
    )
    app = create_app(settings=settings, service=FakeOCRService())
    return TestClient(app)


def test_health_and_readiness_contract() -> None:
    with _client() as client:
        health = client.get("/healthz")
        ready = client.get("/readyz")
        assert health.status_code == 200
        assert ready.status_code == 200
        assert health.json()["worker_id"] == "worker-test"
        assert ready.json()["status"] == "ready"


def test_ocr_success_contract() -> None:
    with _client() as client:
        response = client.post(
            "/api/ocr",
            files={"file": ("document.png", b"png-bytes", "image/png")},
            data={"language": "vie"},
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "success"
        assert payload["worker_id"] == "worker-test"
        assert payload["text"].startswith("ElasticOCR")
        assert payload["worker"] == "worker-test"
        assert payload["language"] == "vie"
        assert payload["processing_time_ms"] == 5
        assert payload["request_id"]


def test_ocr_rejects_unsupported_and_oversized_files() -> None:
    with _client() as client:
        unsupported = client.post(
            "/api/ocr",
            files={"file": ("document.txt", b"text", "text/plain")},
        )
        oversized = client.post(
            "/api/ocr",
            files={"file": ("document.png", b"x" * 129, "image/png")},
        )
        assert unsupported.status_code == 415
        assert unsupported.json()["error"]["code"] == "unsupported_media_type"
        assert oversized.status_code == 413
        assert oversized.json()["error"]["code"] == "file_too_large"


@pytest.mark.parametrize(
    ("failure", "expected_status", "expected_code"),
    [(BusyError(), 429, "busy"), (OCRTimeoutError(), 504, "timed_out")],
)
def test_ocr_resource_failures_are_reported(
    failure: Exception, expected_status: int, expected_code: str
) -> None:
    class FailingOCR(FakeOCRService):
        async def process(
            self, *, content: bytes, filename: str, content_type: str,
            language: str, request_id: str,
        ) -> OCRResult:
            raise failure

    app = create_app(settings=Settings(worker_id="worker-test"), service=FailingOCR())
    with TestClient(app) as client:
        response = client.post(
            "/api/ocr",
            files={"file": ("document.png", b"image", "image/png")},
            data={"language": "eng"},
        )
    assert response.status_code == expected_status
    assert response.json()["error"]["code"] == expected_code
    if expected_status == 429:
        assert response.headers["Retry-After"] == "1"
