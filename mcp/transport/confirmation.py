from fastmcp import Context
from fastmcp.exceptions import ToolError
from mcp.shared.exceptions import MCPError, NoBackChannelError


async def confirm_payment(
    ctx: Context | None,
    amount: int,
    bank_code: str,
    destination: str,
    account_holder: str,
) -> str:
    if ctx is None:
        return "confirmation_unavailable"
    message = (
        f"Konfirmasi Pembayaran\nNominal: Rp{amount:,}\n".replace(",", ".")
        + f"Bank: {bank_code}\nRekening: {destination}\n"
        + f"Penerima: {account_holder}"
    )
    try:
        answer = await ctx.session.elicit_form(
            message=message,
            requested_schema={
                "type": "object",
                "properties": {
                    "confirm": {
                        "type": "boolean",
                        "description": "Konfirmasi Pembayaran",
                    }
                },
                "required": ["confirm"],
            },
            related_request_id=ctx.request_id,
        )
    except (
        ToolError,
        MCPError,
        NoBackChannelError,
        ValueError,
        RuntimeError,
        TimeoutError,
    ):
        return "confirmation_unavailable"
    if answer.action != "accept" or (answer.content or {}).get("confirm") is not True:
        return "cancelled"
    return "confirmed"
