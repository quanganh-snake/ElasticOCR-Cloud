"""Domain models for bounded OCR requests."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Literal, cast
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class OCRStatus(StrEnum):
    ACCEPTED = "accepted"
    PROCESSING = "processing"
    SUCCEEDED = "succeeded"
    REJECTED = "rejected"
    FAILED = "failed"
    TIMED_OUT = "timed_out"


_TERMINAL = {
    OCRStatus.SUCCEEDED,
    OCRStatus.REJECTED,
    OCRStatus.FAILED,
    OCRStatus.TIMED_OUT,
}


class OCRRequest(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    request_id: UUID = Field(default_factory=uuid4)
    filename: str = Field(min_length=1, max_length=255)
    content_type: Literal["image/png", "image/jpeg"]
    size_bytes: int = Field(gt=0)
    language: str = Field(min_length=3, max_length=31, pattern=r"^[a-z]{3}(\+[a-z]{3})*$")
    received_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None
    status: OCRStatus = OCRStatus.ACCEPTED
    worker_id: str = Field(min_length=1)
    text: str | None = None
    error_code: str | None = None

    @classmethod
    def accept(
        cls,
        *,
        filename: str,
        content_type: str,
        size_bytes: int,
        language: str,
        worker_id: str,
        max_file_bytes: int,
        allowed_languages: set[str],
    ) -> OCRRequest:
        if not filename or filename != Path(filename).name:
            raise ValueError("filename must be a safe basename")
        if size_bytes <= 0 or size_bytes > max_file_bytes:
            raise ValueError("file size is outside the allowed range")
        if language not in allowed_languages:
            raise ValueError("language is not enabled")
        if content_type not in {"image/png", "image/jpeg"}:
            raise ValueError("unsupported image content type")
        return cls(
            filename=filename,
            content_type=cast(Literal["image/png", "image/jpeg"], content_type),
            size_bytes=size_bytes,
            language=language,
            worker_id=worker_id,
        )

    def mark_processing(self) -> None:
        self._ensure_not_terminal()
        if self.status is not OCRStatus.ACCEPTED:
            raise ValueError(f"invalid transition from {self.status}")
        self.status = OCRStatus.PROCESSING

    def mark_succeeded(self, text: str) -> None:
        self._ensure_processing()
        self.text = text
        self.status = OCRStatus.SUCCEEDED
        self.completed_at = datetime.now(UTC)

    def mark_failed(self, error_code: str, *, timed_out: bool = False) -> None:
        self._ensure_processing()
        self.error_code = error_code
        self.status = OCRStatus.TIMED_OUT if timed_out else OCRStatus.FAILED
        self.completed_at = datetime.now(UTC)

    def _ensure_processing(self) -> None:
        self._ensure_not_terminal()
        if self.status is not OCRStatus.PROCESSING:
            raise ValueError(f"invalid transition from {self.status}")

    def _ensure_not_terminal(self) -> None:
        if self.status in _TERMINAL:
            raise ValueError("request is already terminal")
