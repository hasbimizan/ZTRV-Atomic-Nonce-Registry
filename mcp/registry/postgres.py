import asyncpg

CONSUME = """
INSERT INTO nonce_registry (nonce, expires_at)
VALUES ($1, clock_timestamp() + make_interval(secs => $2))
ON CONFLICT (nonce) DO NOTHING
RETURNING true
"""


class PostgresRegistry:
    def __init__(self, config):
        self.config = config
        self.pool: asyncpg.Pool | None = None

    async def setup(self) -> None:
        if self.pool is not None:
            raise RuntimeError("registry is already initialized")
        connection = await asyncpg.create_pool(
            host=self.config.POSTGRES_HOST,
            database="ztrv",
            user=self.config.POSTGRES_USER,
            password=self.config.POSTGRES_PASSWORD,
            min_size=1,
            timeout=5,
            command_timeout=5,
        )
        try:
            if not await connection.fetchval("SELECT public.registry_start_cleanup()"):
                raise RuntimeError("PostgreSQL nonce cleanup is unavailable")
        except BaseException:
            await connection.close()
            raise
        self.pool = connection

    async def close(self) -> None:
        connection, self.pool = self.pool, None
        if connection is not None:
            await connection.close()

    async def consume(self, nonce: str, window_seconds: int) -> bool:
        """Acquire only an absent marker. pg_ttl_index removes expired rows."""
        if type(window_seconds) is not int or window_seconds <= 0:
            raise ValueError("nonce window must be positive")
        if self.pool is None:
            raise RuntimeError("registry is not initialized")
        return bool(await self.pool.fetchval(CONSUME, nonce, window_seconds))
