import secrets

import settings
from fastmcp.server.auth import AccessToken, TokenVerifier
from fastmcp.server.dependencies import get_access_token


class ServiceTokenVerifier(TokenVerifier):
    """Authenticate the configured payment-service token."""

    async def verify_token(self, token: str) -> AccessToken | None:
        if not settings.MCP_TOKEN or not secrets.compare_digest(
            token.encode(), settings.MCP_TOKEN.encode()
        ):
            return None
        return AccessToken(
            token=token,
            client_id=settings.AGENT_ID,
            scopes=["payment"],
            subject=settings.AGENT_ID,
        )


def caller_id() -> str:
    token = get_access_token()
    if (
        token is None
        or token.client_id != settings.AGENT_ID
        or "payment" not in token.scopes
    ):
        raise PermissionError("authenticated payment agent required")
    return token.client_id
