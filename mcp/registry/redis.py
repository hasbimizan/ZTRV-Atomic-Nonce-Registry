import redis.asyncio as redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff


class RedisRegistry:
    def __init__(self, config):
        self.config = config
        self.client: redis.Redis | None = None

    async def setup(self) -> None:
        if self.client is not None:
            raise RuntimeError("registry is already initialized")
        connection = redis.from_url(
            self.config.REDIS_URL,
            decode_responses=True,
            retry=Retry(NoBackoff(), 0),
            socket_timeout=5,
            socket_connect_timeout=5,
        )
        try:
            await connection.ping()
        except BaseException:
            await connection.aclose()
            raise
        self.client = connection

    async def close(self) -> None:
        connection, self.client = self.client, None
        if connection is not None:
            await connection.aclose()

    async def consume(self, nonce: str, window_seconds: int) -> bool:
        """Lan Algorithm 1 line 17 retains the full window from first consume."""
        if self.client is None:
            raise RuntimeError("registry is not initialized")
        if type(window_seconds) is not int or window_seconds <= 0:
            raise ValueError("nonce window must be positive")
        is_first = await self.client.set(
            f"nonce:{nonce}", "1", nx=True, ex=window_seconds
        )
        return bool(is_first)
