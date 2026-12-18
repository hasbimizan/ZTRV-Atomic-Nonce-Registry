import verifier
from starlette.requests import Request
from starlette.responses import JSONResponse

from transport.auth import ServiceTokenVerifier


async def route_verify(request: Request) -> JSONResponse:
    authorization = request.headers.get("authorization", "")
    if not authorization.startswith("Bearer "):
        return JSONResponse({"decision": "unauthorized"}, status_code=401)
    token = await ServiceTokenVerifier().verify_token(authorization[7:])
    if token is None:
        return JSONResponse({"decision": "unauthorized"}, status_code=401)
    try:
        values = await request.json()
        if not isinstance(values, dict) or set(values) != {
            "nonce",
            "transaction_id",
            "amount",
            "bank_code",
            "destination",
        }:
            raise ValueError("invalid verification request")
        result = await verifier.verify(**values, agent_id=token.client_id)
    except (ValueError, TypeError, RecursionError):
        return JSONResponse({"decision": "invalid_request"}, status_code=400)
    result.pop("authorization_expires_at", None)
    return JSONResponse(result)


async def route_mcp_head(request: Request) -> JSONResponse:
    """Answer client content-type discovery without opening a protocol session."""
    authorization = request.headers.get("authorization", "")
    if not authorization.startswith("Bearer "):
        return JSONResponse({}, status_code=401)
    token = await ServiceTokenVerifier().verify_token(authorization[7:])
    if token is None:
        return JSONResponse({}, status_code=401)
    return JSONResponse({})
