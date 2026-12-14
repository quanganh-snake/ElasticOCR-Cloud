"""Bounded, timeout-aware OCR execution with guaranteed temporary-file cleanup."""

from __future__ import annotations

import asyncio
import os
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytesseract
from PIL import Image

from elasticocr_worker.health import HealthState
from elasticocr_worker.metrics import WorkerMetrics


class BusyError(RuntimeError):
    pass


class OCRTimeoutError(TimeoutError):
    pass


class InvalidImageError(ValueError):
    pass


class ImageTooLargeError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class OCRResult:
    text: str
    duration_ms: int


def _default_engine(path: Path, language: str, timeout: float) -> str:
    try:
        with Image.open(path) as image:
            if image.width * image.height > 12_000_000:
                raise ImageTooLargeError("image exceeds 12 megapixels")
            if image.format not in {"PNG", "JPEG"} or (
                image.format == "PNG" and path.suffix != ".png"
            ) or (image.format == "JPEG" and path.suffix != ".jpg"):
                raise InvalidImageError("image content does not match declared type")
            image.verify()
        with Image.open(path) as image:
            try:
                return str(pytesseract.image_to_string(image, lang=language, timeout=timeout))
            except RuntimeError as exc:
                if str(exc) == "Tesseract process timeout":
                    raise OCRTimeoutError("OCR processing deadline exceeded") from exc
                raise
    except (OCRTimeoutError, ImageTooLargeError, InvalidImageError):
        raise
    except (OSError, ValueError) as exc:
        raise InvalidImageError("image cannot be decoded") from exc


class OCRService:
    def __init__(
        self,
        *,
        health: HealthState,
        temp_dir: Path,
        max_concurrency: int,
        timeout_seconds: float,
        engine: Callable[[Path, str], str] | None = None,
        metrics: WorkerMetrics | None = None,
    ) -> None:
        self.health = health
        self.temp_dir = temp_dir
        self.timeout_seconds = timeout_seconds
        self._engine = (
            engine if engine is not None
            else lambda path, language: _default_engine(path, language, timeout_seconds)
        )
        self._built_in_engine = engine is None
        self._max_concurrency = max_concurrency
        self._active = 0
        self._active_lock = asyncio.Lock()
        self.metrics = metrics

    async def process(
        self,
        *,
        content: bytes,
        filename: str,
        content_type: str,
        language: str,
        request_id: str,
    ) -> OCRResult:
        del filename, request_id
        async with self._active_lock:
            if self._active >= self._max_concurrency:
                raise BusyError("worker concurrency limit reached")
            self._active += 1
        suffix = ".png" if content_type == "image/png" else ".jpg"
        path: Path | None = None
        started = time.monotonic()
        outcome = "failed"
        try:
            self.health.begin_request()
            if self.metrics:
                self.metrics.set_inflight(self.health.inflight)
            self.temp_dir.mkdir(parents=True, exist_ok=True)
            descriptor, raw_path = tempfile.mkstemp(prefix="ocr-", suffix=suffix, dir=self.temp_dir)
            path = Path(raw_path)
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                text = await asyncio.wait_for(
                    asyncio.to_thread(self._engine, path, language),
                    timeout=(
                        self.timeout_seconds + 1
                        if self._built_in_engine
                        else self.timeout_seconds
                    ),
                )
            except TimeoutError as exc:
                outcome = "timed_out"
                raise OCRTimeoutError("OCR processing deadline exceeded") from exc
            outcome = "succeeded"
            return OCRResult(text=text, duration_ms=round((time.monotonic() - started) * 1000))
        finally:
            if path is not None:
                path.unlink(missing_ok=True)
            self.health.end_request()
            async with self._active_lock:
                self._active -= 1
            duration = time.monotonic() - started
            if self.metrics:
                self.metrics.set_inflight(self.health.inflight)
                self.metrics.observe(outcome, duration)
