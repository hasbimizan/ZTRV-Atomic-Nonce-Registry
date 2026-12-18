from contextlib import asynccontextmanager

import settings
import verifier
from fastmcp import FastMCP
from integrations.brick import BrickGateway
from integrations.receipts import ReceiptStore
from services.payments import PaymentService
from starlette.routing import Route
from transport.auth import ServiceTokenVerifier
from transport.routes import route_mcp_head, route_verify
from transport.tools import register_tools


def create_server(service: PaymentService | None = None) -> FastMCP:
    gateway = None
    if service is None:
        gateway = BrickGateway(settings, ReceiptStore(settings.CALLBACK_DB_PATH))
        service = PaymentService(gateway, verifier)

    @asynccontextmanager
    async def lifespan(app):
        if gateway is None:
            yield
            return
        settings.validate()
        try:
            await verifier.setup()
            await gateway.setup()
            yield
        finally:
            try:
                await gateway.close()
            finally:
                await verifier.close()

    server = FastMCP(
        "Pembayaran",
        auth=ServiceTokenVerifier(required_scopes=["payment"]),
        lifespan=lifespan,
        mask_error_details=True,
        strict_input_validation=True,
    )
    register_tools(server, service)
    server.custom_route("/verify", methods=["POST"])(route_verify)
    return server


def build_http_app(server: FastMCP | None = None):
    server = create_server() if server is None else server
    app = server.http_app(stateless_http=False, json_response=False)
    # Content-type discovery must precede the protocol route matching HEAD.
    app.router.routes.insert(0, Route("/mcp", route_mcp_head, methods=["HEAD"]))
    return app
