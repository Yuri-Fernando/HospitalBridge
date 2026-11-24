"""Bound ingest bodies while the ASGI server is receiving them."""
from fastapi import HTTPException
from starlette.types import ASGIApp, Receive, Scope, Send

MAX_INGEST_BYTES = 1024 * 1024


class IngestBodyLimit:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (scope["type"] != "http" or scope["method"] != "POST"
                or not scope["path"].startswith("/api/v1/ingest/")):
            await self.app(scope, receive, send)
            return

        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > MAX_INGEST_BYTES:
                    raise HTTPException(413, "Ingest body exceeds 1 MiB")
            return message

        await self.app(scope, limited_receive, send)
