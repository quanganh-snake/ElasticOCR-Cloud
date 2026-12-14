"""Consumer-visible limits and diagnostics of the OCR application."""

from io import BytesIO
from pathlib import Path

import pytest
from elasticocr_worker.main import create_app
from elasticocr_worker.ocr_service import ImageTooLargeError, InvalidImageError, _default_engine
from elasticocr_worker.settings import Settings
from fastapi.testclient import TestClient
from PIL import Image


def test_pixel_limit_rejects_before_ocr(tmp_path: Path) -> None:
    oversized = tmp_path / "large.png"
    Image.new("1", (4000, 3001)).save(oversized)
    with pytest.raises(ImageTooLargeError):
        _default_engine(oversized, "eng", 1)

def test_pixel_limit_returns_413_without_persisting_image(tmp_path: Path) -> None:
    buffer = BytesIO()
    Image.new("1", (4000, 3001)).save(buffer, format="PNG")
    app = create_app(settings=Settings(temp_dir=tmp_path, languages="eng"))
    with TestClient(app) as client:
        response = client.post(
            "/api/ocr", files={"file": ("large.png", buffer.getvalue(), "image/png")},
            data={"language": "eng"},
        )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "image_too_large"
    assert list(tmp_path.iterdir()) == []


def test_mime_mismatch_is_invalid_image(tmp_path: Path) -> None:
    image = tmp_path / "wrong.jpg"
    Image.new("RGB", (10, 10)).save(image, format="PNG")
    with pytest.raises(InvalidImageError):
        _default_engine(image, "eng", 1)


def test_large_body_rejected_before_multipart_processing() -> None:
    app = create_app(settings=Settings(max_file_bytes=128))
    with TestClient(app) as client:
        response = client.post(
            "/api/ocr",
            files={"file": ("scan.png", b"x" * 70_000, "image/png")},
        )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "file_too_large"


def test_engine_health_and_instance(monkeypatch: pytest.MonkeyPatch) -> None:
    import pytesseract

    app = create_app(settings=Settings(worker_id="worker-42"))
    monkeypatch.setattr(pytesseract, "get_languages", lambda config: ["eng", "vie"])
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/instance").json() == {"worker": "worker-42"}
        monkeypatch.setattr(pytesseract, "get_languages", lambda config: ["eng"])
        assert client.get("/health").status_code == 503


def test_settings_cannot_exceed_worker_contract() -> None:
    from pydantic import ValidationError

    for override in (
        {"max_file_bytes": 5 * 1024 * 1024 + 1},
        {"max_concurrency": 2},
        {"ocr_timeout_seconds": 31},
        {"languages": "vie+eng"},
    ):
        with pytest.raises(ValidationError):
            Settings(**override)


def test_metrics_are_exposed_without_redirect() -> None:
    with TestClient(create_app(settings=Settings(worker_id="metrics-test"))) as client:
        response = client.get("/metrics", follow_redirects=False)
    assert response.status_code == 200
    assert b'elasticocr_ready{worker_id="metrics-test"}' in response.content
