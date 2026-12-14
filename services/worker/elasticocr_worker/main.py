"""ElasticOCR worker application factory and executable entrypoint."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from math import ceil
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from elasticocr_worker.api import OCRProcessor, build_router
from elasticocr_worker.body_limit import OCRBodyLimit
from elasticocr_worker.demo import build_demo_router
from elasticocr_worker.health import HealthState
from elasticocr_worker.logging import configure_logging
from elasticocr_worker.metrics import WorkerMetrics
from elasticocr_worker.ocr_service import OCRService
from elasticocr_worker.settings import Settings
from elasticocr_worker.simulation import ScalingSimulation


def create_app(settings: Settings | None = None, service: OCRProcessor | None = None) -> FastAPI:
    settings = settings or Settings()
    health = HealthState(settings.resolved_worker_id)
    metrics = WorkerMetrics(settings.resolved_worker_id)
    if service is None:
        service = OCRService(
            health=health,
            metrics=metrics,
            temp_dir=settings.temp_dir,
            max_concurrency=settings.max_concurrency,
            timeout_seconds=settings.ocr_timeout_seconds,
        )
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            health.set_draining()
            metrics.set_ready(False)

    app = FastAPI(title="ElasticOCR Worker API", version="1.0.0", lifespan=lifespan)
    app.add_middleware(OCRBodyLimit, max_file_bytes=settings.max_file_bytes)
    app.state.settings = settings
    app.state.health = health
    app.state.metrics = metrics
    app.state.ocr_service = service
    simulation = ScalingSimulation()
    app.state.simulation = simulation

    @app.middleware("http")
    async def request_id_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        request.scope["headers"].append((b"x-request-id", request_id.encode("ascii")))
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    app.include_router(build_router(settings, health, service))
    app.include_router(build_demo_router(simulation, settings.max_file_bytes))

    @app.get("/metrics", include_in_schema=False)
    def metrics_endpoint() -> Response:
        return Response(generate_latest(metrics.registry), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()


def run() -> None:
    settings = Settings()
    configure_logging(settings.log_level)
    uvicorn.run(
        "elasticocr_worker.main:app",
        host=settings.host,
        port=settings.port,
        log_config=None,
        timeout_graceful_shutdown=ceil(settings.ocr_timeout_seconds) + 5,
    )


if __name__ == "__main__":
    run()
