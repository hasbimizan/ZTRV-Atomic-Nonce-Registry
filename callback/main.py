import asyncio
import json

import settings
import uvicorn
from integrations.receipts import ReceiptStore
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


async def receive(request: Request) -> JSONResponse:
    if (
        request.headers.get("content-length", "").isdigit()
        and int(request.headers["content-length"]) > 65536
    ):
        return JSONResponse({"ok": False}, status_code=413)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 65536:
            return JSONResponse({"ok": False}, status_code=413)
        raw.extend(chunk)
    try:
        payload = json.loads(raw)
    except (ValueError, RecursionError):
        return JSONResponse({"ok": False}, status_code=400)
    data = payload.get("data", {}) if isinstance(payload, dict) else {}
    attributes = data.get("attributes", {}) if isinstance(data, dict) else {}
    reference = attributes.get("referenceId") if isinstance(attributes, dict) else None
    reference = reference or request.headers.get("x-brick-test-reference")
    if not reference and isinstance(payload, dict):
        reference = payload.get("referenceId")
    if not isinstance(reference, str) or not reference or len(reference) > 128:
        return JSONResponse({"ok": False}, status_code=400)
    # Notifications are evidence of receipt, never trusted payment verdicts.
    # The authenticated status API remains the authority for final payment status.
    await asyncio.to_thread(receipts.store, reference, bytes(raw))
    return JSONResponse({"ok": True, "referenceId": reference})


receipts = ReceiptStore(settings.CALLBACK_DB_PATH)


app = Starlette(
    routes=[
        Route(settings.CALLBACK_PATH or "/brick/callback", receive, methods=["POST"])
    ]
)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=18001, log_level="info")
