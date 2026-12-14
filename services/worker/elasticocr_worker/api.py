"""HTTP API matching the versioned ElasticOCR OpenAPI contract."""

from __future__ import annotations

from typing import Annotated, Any, Protocol
from uuid import uuid4

import pytesseract
from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from elasticocr_worker.health import HealthState
from elasticocr_worker.models import OCRRequest
from elasticocr_worker.ocr_service import (
    BusyError,
    ImageTooLargeError,
    InvalidImageError,
    OCRResult,
    OCRTimeoutError,
)
from elasticocr_worker.settings import Settings


class OCRProcessor(Protocol):
    async def process(
        self,
        *,
        content: bytes,
        filename: str,
        content_type: str,
        language: str,
        request_id: str,
    ) -> OCRResult: ...


def _error(request_id: str, status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "error",
            "request_id": request_id,
            "error": {"code": code, "message": message},
        },
    )


def build_router(settings: Settings, health: HealthState, service: OCRProcessor) -> APIRouter:
    router = APIRouter()

    @router.get("/healthz")
    async def healthz() -> dict[str, Any]:
        return {
            "status": "healthy",
            "worker_id": settings.resolved_worker_id,
            "inflight": health.inflight,
        }

    @router.get("/health", response_model=None)
    def health_check() -> dict[str, str] | JSONResponse:
        if not health.ready:
            return _error(str(uuid4()), 503, "not_ready", "worker is not accepting requests")
        try:
            available = set(pytesseract.get_languages(config=""))
            if not settings.allowed_languages <= available:
                raise RuntimeError("OCR language data unavailable")
        except (OSError, RuntimeError, pytesseract.TesseractError):
            return _error(str(uuid4()), 503, "ocr_unavailable", "OCR engine is unavailable")
        return {"status": "healthy"}

    @router.get("/instance")
    async def instance() -> dict[str, str]:
        return {"worker": settings.resolved_worker_id}

    @router.get("/readyz", response_model=None)
    async def readyz() -> dict[str, Any] | JSONResponse:
        if not health.ready:
            return _error(str(uuid4()), 503, "not_ready", "worker is not accepting requests")
        return {
            "status": "ready",
            "worker_id": settings.resolved_worker_id,
            "inflight": health.inflight,
        }

    @router.post("/api/ocr", response_model=None)
    async def recognize(
        request: Request,
        file: Annotated[UploadFile, File()],
        language: str = Form(default="vie"),
    ) -> dict[str, Any] | JSONResponse:
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        content_type = file.content_type or ""
        if content_type not in {"image/png", "image/jpeg"}:
            await file.close()
            return _error(
                request_id, 415, "unsupported_media_type", "only PNG and JPEG are allowed"
            )
        content = await file.read(settings.max_file_bytes + 1)
        filename = file.filename or "upload"
        await file.close()
        if len(content) > settings.max_file_bytes:
            return _error(request_id, 413, "file_too_large", "file exceeds configured size limit")
        if not content:
            return _error(request_id, 400, "invalid_file", "file is empty")
        try:
            model = OCRRequest.accept(
                filename=filename,
                content_type=content_type,
                size_bytes=len(content),
                language=language,
                worker_id=settings.resolved_worker_id,
                max_file_bytes=settings.max_file_bytes,
                allowed_languages=settings.allowed_languages,
            )
        except (ValueError, ValidationError) as exc:
            code = "unsupported_language" if "language" in str(exc).lower() else "invalid_file"
            return _error(request_id, 400, code, str(exc))
        model.request_id = request_id  # type: ignore[assignment]
        model.mark_processing()
        try:
            result = await service.process(
                content=content,
                filename=filename,
                content_type=content_type,
                language=language,
                request_id=request_id,
            )
        except BusyError:
            response = _error(request_id, 429, "busy", "worker concurrency limit reached")
            response.headers["Retry-After"] = "1"
            return response
        except OCRTimeoutError:
            model.mark_failed("timed_out", timed_out=True)
            return _error(request_id, 504, "timed_out", "OCR processing deadline exceeded")
        except ImageTooLargeError:
            model.mark_failed("image_too_large")
            return _error(request_id, 413, "image_too_large", "image exceeds 12 megapixels")
        except InvalidImageError:
            model.mark_failed("invalid_file")
            return _error(request_id, 400, "invalid_file", "image cannot be decoded")
        except Exception:
            model.mark_failed("internal_error")
            return _error(request_id, 500, "internal_error", "OCR processing failed")
        model.mark_succeeded(result.text)
        return {
            "status": "success",
            "request_id": request_id,
            "worker": settings.resolved_worker_id,
            "worker_id": settings.resolved_worker_id,
            "text": result.text,
            "language": language,
            "processing_time_ms": result.duration_ms,
            "duration_ms": result.duration_ms,
        }
    return router
