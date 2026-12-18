import re
import base64
import json
from functools import partial

from fastmcp import Context, FastMCP
from mcp.types import CallToolResult, ImageContent, TextContent
from services.payments import PaymentService

from transport.auth import caller_id
from transport.confirmation import confirm_payment
from integrations.proof_image import render_proof_images


def register_tools(mcp: FastMCP, service: PaymentService) -> None:
    @mcp.tool(annotations={"readOnlyHint": True})
    async def find_bank_code(bank_name: str) -> list:
        """Cari kode bank atau e-wallet yang dipakai payment gateway."""
        caller_id()
        return await service.gateway.find_banks(bank_name)

    @mcp.tool
    async def request_payment_authorization(
        amount: int, bank_code: str, destination: str, ctx: Context = None
    ) -> dict:
        """Terbitkan otorisasi sekali pakai untuk nominal dan tujuan pembayaran."""
        return await service.request_payment_authorization(
            amount,
            bank_code,
            destination,
            agent_id=caller_id(),
            confirm=partial(confirm_payment, ctx),
        )

    @mcp.tool
    async def execute_payment(
        transaction_id: str, nonce: str, amount: int, bank_code: str, destination: str
    ) -> CallToolResult:
        """Jalankan pembayaran dengan nominal dan tujuan yang sama dengan otorisasi."""
        result = await service.execute_payment(
            transaction_id, nonce, amount, bank_code, destination, agent_id=caller_id()
        )
        return await payment_result_with_proof(service, transaction_id, result)

    @mcp.tool(annotations={"readOnlyHint": True})
    async def get_payment_status(transaction_id: str) -> dict:
        """Read a prior payment status without consuming or issuing a mandate."""
        caller_id()
        if not re.fullmatch(r"demo-[a-f0-9]{16}", transaction_id):
            raise ValueError("invalid transaction_id")
        return await service.gateway.get_status(transaction_id)

    @mcp.tool(annotations={"readOnlyHint": True})
    async def get_transfer_proof(transaction_id: str) -> list[ImageContent]:
        """Return photos rendered from the official Brick transfer PDF."""
        caller_id()
        if not re.fullmatch(r"demo-[a-f0-9]{16}", transaction_id):
            raise ValueError("invalid transaction_id")
        pdf = await service.gateway.download_transfer_proof(transaction_id)
        return await render_proof_images(pdf)


async def payment_result_with_proof(
    service: PaymentService, transaction_id: str, result: dict
) -> CallToolResult:
    content = []
    if (result.get("payment") or {}).get("status") == "completed":
        try:
            pdf = await service.gateway.download_transfer_proof(transaction_id)
            content.extend(await render_proof_images(pdf))
            result["receipt"] = {"status": "available", "format": "image/png"}
        except (RuntimeError, ValueError, OSError):
            result["receipt"] = {"status": "unavailable"}
    content.insert(0, TextContent(type="text", text=json.dumps(result)))
    return CallToolResult(content=content, structuredContent=result)
