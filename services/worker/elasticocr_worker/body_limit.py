"""Reject oversized OCR bodies before Starlette parses multipart uploads."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from uuid import uuid4

from starlette.responses import JSONResponse
from starlette.types import Message, Receive, Scope, Send


class OCRBodyLimit:
    def __init__(
        self, app: Callable[[Scope, Receive, Send], Awaitable[None]], max_file_bytes: int
    ) -> None:
        self.app = app
        # Multipart framing/headers need some space in addition to the image.
        self.limit = max_file_bytes + 64 * 1024

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] != "/api/ocr" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return

        async def reject() -> None:
            response = JSONResponse(
                {
                    "status": "error",
                    "request_id": str(uuid4()),
                    "error": {
                        "code": "file_too_large",
                        "message": "upload exceeds configured size limit",
                    },
                },
                status_code=413,
            )
            await response(scope, receive, send)

        headers = dict(scope["headers"])
        try:
            declared = int(headers.get(b"content-length", b"0"))
        except ValueError:
            declared = 0
        if declared > self.limit:
            await reject()
            return
        chunks: list[bytes] = []
        total = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            total += len(chunk)
            if total > self.limit:
                await reject()
                return
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        body = b"".join(chunks)
        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
