"""Same-origin browser preview; OCR remains exclusively in the worker API."""

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from elasticocr_worker.simulation import ScalingSimulation

_ASSETS = Path(__file__).with_name("demo_assets")


class DemoUpload(BaseModel):
    image_bytes: int = Field(gt=0)


def build_demo_router(simulation: ScalingSimulation, max_file_bytes: int) -> APIRouter:
    router = APIRouter(include_in_schema=False)

    @router.get("/")
    def upload_index() -> FileResponse:
        return FileResponse(_ASSETS / "ocr.html", media_type="text/html")

    @router.get("/ocr-ui.js")
    def upload_script() -> FileResponse:
        return FileResponse(_ASSETS / "ocr.js", media_type="text/javascript")

    @router.get("/ocr-ui.css")
    def upload_stylesheet() -> FileResponse:
        return FileResponse(_ASSETS / "ocr.css", media_type="text/css")

    @router.get("/demo")
    @router.get("/demo/")
    def index() -> FileResponse:
        return FileResponse(_ASSETS / "index.html", media_type="text/html")

    @router.get("/demo/app.js")
    def script() -> FileResponse:
        return FileResponse(_ASSETS / "app.js", media_type="text/javascript")

    @router.get("/demo/style.css")
    def stylesheet() -> FileResponse:
        return FileResponse(_ASSETS / "style.css", media_type="text/css")

    @router.post("/demo/simulations")
    def begin_simulation(upload: DemoUpload) -> dict[str, Any]:
        if upload.image_bytes > max_file_bytes:
            raise HTTPException(status_code=413, detail="Image exceeds the worker upload limit.")
        return simulation.start(upload.image_bytes)

    @router.get("/demo/simulations/{session_id}")
    def simulation_status(session_id: str) -> dict[str, Any]:
        try:
            return simulation.snapshot(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Unknown simulation.") from exc

    return router
