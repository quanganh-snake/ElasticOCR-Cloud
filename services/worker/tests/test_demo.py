"""The preview is served by the same worker origin as its OCR endpoint."""

from elasticocr_worker.main import create_app
from elasticocr_worker.ocr_service import OCRResult
from elasticocr_worker.settings import Settings
from elasticocr_worker.simulation import TRIGGER_BYTES
from fastapi.testclient import TestClient


class CapturingOCR:
    def __init__(self) -> None:
        self.received: bytes | None = None

    async def process(
        self, *, content: bytes, filename: str, content_type: str, language: str, request_id: str
    ) -> OCRResult:
        self.received = content
        return OCRResult(text="Line one\nLine two", duration_ms=27)


def test_preview_and_ocr_are_available_on_same_origin() -> None:
    service = CapturingOCR()
    app = create_app(settings=Settings(worker_id="preview-test"), service=service)
    with TestClient(app) as client:
        page = client.get("/demo")
        script = client.get("/demo/app.js")
        styles = client.get("/demo/style.css")
        result = client.post(
            "/api/ocr",
            files={"file": ("scan.png", b"image-content", "image/png")},
        )
    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")
    assert script.status_code == 200
    assert script.headers["content-type"].startswith("text/javascript")
    assert styles.status_code == 200 and styles.headers["content-type"].startswith("text/css")
    assert result.status_code == 200
    assert result.json()["text"] == "Line one\nLine two"
    assert result.json()["worker_id"] == "preview-test"
    assert result.json()["duration_ms"] == 27
    assert service.received == b"image-content"


def test_preview_endpoint_reports_real_upload_errors() -> None:
    app = create_app(settings=Settings(worker_id="preview-test"), service=CapturingOCR())
    with TestClient(app) as client:
        response = client.post(
            "/api/ocr",
            files={"file": ("bad.gif", b"not-an-image", "image/gif")},
        )
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "unsupported_media_type"


def test_large_upload_simulation_transitions_from_one_to_two_to_one() -> None:
    now = [1_800_000_000.0]
    app = create_app(settings=Settings(worker_id="preview-test"), service=CapturingOCR())
    other_worker = create_app(settings=Settings(worker_id="other-worker"), service=CapturingOCR())
    app.state.simulation.clock = lambda: now[0]
    other_worker.state.simulation.clock = lambda: now[0]
    with TestClient(app) as client:
        small = client.post("/demo/simulations", json={"image_bytes": TRIGGER_BYTES - 1})
        assert small.json()["triggered"] is False

        created = client.post("/demo/simulations", json={"image_bytes": TRIGGER_BYTES})
        assert created.status_code == 200
        initial = created.json()
        assert initial["ready_workers"] == 1
        assert initial["vm_state"] == "BUILD"
        assert initial["events"][0]["api"] == "POST /compute/v2.1/servers"
        session_id = initial["simulation_id"]
        vm_id = initial["vm_id"]
        now[0] += 2
        with TestClient(other_worker) as second_client:
            active = second_client.get(f"/demo/simulations/{session_id}").json()
        assert active["vm_id"] == vm_id
        assert active["ready_workers"] == 2
        assert active["vm_state"] == "ACTIVE"
        now[0] += 3
        draining = client.get(f"/demo/simulations/{session_id}").json()
        assert draining["ready_workers"] == 1
        assert draining["vm_state"] == "DELETING"
        assert draining["events"][-1]["api"] == f"DELETE /compute/v2.1/servers/{vm_id}"
        now[0] += 2
        removed = client.get(f"/demo/simulations/{session_id}").json()
        assert removed["ready_workers"] == 1
        assert removed["vm_state"] == "DELETED"
        assert removed["complete"] is True
        assert len(removed["events"]) == 4


def test_simulation_rejects_oversized_metadata_and_unknown_session() -> None:
    app = create_app(settings=Settings(max_file_bytes=TRIGGER_BYTES), service=CapturingOCR())
    with TestClient(app) as client:
        oversized = client.post("/demo/simulations", json={"image_bytes": TRIGGER_BYTES + 1})
        assert oversized.status_code == 413
        assert client.post("/demo/simulations", json={"image_bytes": 0}).status_code == 422
        assert client.get("/demo/simulations/unknown").status_code == 404
        created = client.post("/demo/simulations", json={"image_bytes": TRIGGER_BYTES}).json()
        started_ms = int(created["simulation_id"].split("-", 1)[0])
        app.state.simulation.clock = lambda: started_ms / 1000 + 121
        assert client.get(f"/demo/simulations/{created['simulation_id']}").status_code == 404


def test_shutdown_drains_readiness_and_metrics() -> None:
    from prometheus_client import generate_latest

    app = create_app(settings=Settings(worker_id="shutdown-test"), service=CapturingOCR())
    with TestClient(app) as client:
        assert client.get("/readyz").status_code == 200
    assert not app.state.health.ready
    assert b'elasticocr_ready{worker_id="shutdown-test"} 0.0' in generate_latest(
        app.state.metrics.registry
    )
