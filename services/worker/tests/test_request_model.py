from pathlib import Path

import pytest
from elasticocr_worker.models import OCRRequest, OCRStatus
from pydantic import ValidationError


def test_request_lifecycle_success() -> None:
    request = OCRRequest.accept(
        filename="document.png",
        content_type="image/png",
        size_bytes=512,
        language="vie",
        worker_id="worker-1",
        max_file_bytes=1024,
        allowed_languages={"vie", "eng"},
    )
    assert request.status is OCRStatus.ACCEPTED
    request.mark_processing()
    request.mark_succeeded("Xin chao")
    assert request.status is OCRStatus.SUCCEEDED
    assert request.text == "Xin chao"
    assert request.completed_at is not None


def test_request_rejects_path_traversal_and_invalid_type() -> None:
    with pytest.raises(ValueError, match="safe basename"):
        OCRRequest.accept(
            filename="../secret.png",
            content_type="image/png",
            size_bytes=1,
            language="vie",
            worker_id="worker-1",
            max_file_bytes=1024,
            allowed_languages={"vie", "eng"},
        )
    with pytest.raises(ValidationError):
        OCRRequest(
            filename=Path("document.txt").name,
            content_type="text/plain",
            size_bytes=1,
            language="vie",
            worker_id="worker-1",
        )


def test_request_rejects_oversized_and_unsupported_language() -> None:
    with pytest.raises(ValueError, match="size"):
        OCRRequest.accept(
            filename="large.png",
            content_type="image/png",
            size_bytes=2048,
            language="vie",
            worker_id="worker-1",
            max_file_bytes=1024,
            allowed_languages={"vie", "eng"},
        )
    with pytest.raises(ValueError, match="language"):
        OCRRequest.accept(
            filename="document.png",
            content_type="image/png",
            size_bytes=1,
            language="deu",
            worker_id="worker-1",
            max_file_bytes=1024,
            allowed_languages={"vie", "eng"},
        )


def test_terminal_request_cannot_transition_again() -> None:
    request = OCRRequest.accept(
        filename="document.jpg",
        content_type="image/jpeg",
        size_bytes=10,
        language="vie",
        worker_id="worker-1",
        max_file_bytes=1024,
        allowed_languages={"vie", "eng"},
    )
    request.mark_processing()
    request.mark_failed("ocr_failed")
    with pytest.raises(ValueError, match="terminal"):
        request.mark_processing()
