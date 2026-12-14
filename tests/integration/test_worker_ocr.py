import asyncio
from pathlib import Path

import pytest
from elasticocr_worker.health import HealthState
from elasticocr_worker.ocr_service import BusyError, OCRService, OCRTimeoutError


@pytest.mark.asyncio
async def test_service_processes_and_cleans_temp_file(tmp_path: Path) -> None:
    observed: list[Path] = []

    def engine(path: Path, language: str) -> str:
        observed.append(path)
        assert path.exists()
        assert language == "vie"
        return "ElasticOCR Xin chao Hello"

    health = HealthState("worker-test")
    service = OCRService(
        engine=engine,
        health=health,
        temp_dir=tmp_path,
        max_concurrency=1,
        timeout_seconds=1,
    )
    result = await service.process(
        content=b"image",
        filename="document.png",
        content_type="image/png",
        language="vie",
        request_id="00000000-0000-0000-0000-000000000001",
    )
    assert result.text.startswith("ElasticOCR")
    assert health.inflight == 0
    assert observed and not observed[0].exists()
    assert list(tmp_path.iterdir()) == []  # noqa: ASYNC240 - only after the awaited request


@pytest.mark.asyncio
async def test_service_times_out_and_cleans_temp_file(tmp_path: Path) -> None:
    def slow_engine(path: Path, language: str) -> str:
        import time

        time.sleep(0.1)
        return "late"

    health = HealthState("worker-test")
    service = OCRService(
        engine=slow_engine,
        health=health,
        temp_dir=tmp_path,
        max_concurrency=1,
        timeout_seconds=0.01,
    )
    with pytest.raises(OCRTimeoutError):
        await service.process(
            content=b"image",
            filename="document.png",
            content_type="image/png",
            language="vie",
            request_id="00000000-0000-0000-0000-000000000002",
        )
    assert health.inflight == 0
    assert list(tmp_path.iterdir()) == []  # noqa: ASYNC240 - only after the awaited request


@pytest.mark.asyncio
async def test_service_rejects_when_concurrency_is_full(tmp_path: Path) -> None:

    def engine(path: Path, language: str) -> str:
        import time

        time.sleep(0.05)
        return "done"

    health = HealthState("worker-test")
    service = OCRService(
        engine=engine,
        health=health,
        temp_dir=tmp_path,
        max_concurrency=1,
        timeout_seconds=1,
    )
    first = asyncio.create_task(
        service.process(
            content=b"one",
            filename="one.png",
            content_type="image/png",
            language="vie",
            request_id="00000000-0000-0000-0000-000000000003",
        )
    )
    for _ in range(100):
        if health.inflight == 1:
            break
        await asyncio.sleep(0.001)
    with pytest.raises(BusyError):
        await service.process(
            content=b"two",
            filename="two.png",
            content_type="image/png",
            language="vie",
            request_id="00000000-0000-0000-0000-000000000004",
        )
    await first


@pytest.mark.asyncio
async def test_tesseract_deadline_terminates_before_cleanup(
    tmp_path: Path, monkeypatch
) -> None:
    fixture = Path(__file__).parents[1] / "fixtures/elasticocr-vie-eng.png"
    captured: list[float] = []

    def timed_out(image, *, lang: str, timeout: float) -> str:
        captured.append(timeout)
        raise RuntimeError("Tesseract process timeout")

    monkeypatch.setattr("elasticocr_worker.ocr_service.pytesseract.image_to_string", timed_out)
    service = OCRService(
        health=HealthState("worker-deadline"),
        temp_dir=tmp_path,
        max_concurrency=1,
        timeout_seconds=0.5,
    )
    with pytest.raises(OCRTimeoutError):
        await service.process(
            content=fixture.read_bytes(),
            filename="scan.png",
            content_type="image/png",
            language="vie",
            request_id="00000000-0000-0000-0000-000000000005",
        )
    assert captured == [0.5]
    assert list(tmp_path.iterdir()) == []  # noqa: ASYNC240 - after awaited worker completion
