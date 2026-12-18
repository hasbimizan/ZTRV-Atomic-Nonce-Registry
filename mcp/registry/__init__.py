from typing import Protocol

import asyncpg
import settings
from redis.exceptions import RedisError

ERRORS = (RedisError, asyncpg.PostgresError, OSError, TimeoutError, RuntimeError)


class NonceRegistry(Protocol):
    async def setup(self) -> None: ...
    async def close(self) -> None: ...
    async def consume(self, nonce: str, window_seconds: int) -> bool: ...


def create_registry(config) -> NonceRegistry:
    if config.REGISTRY_BACKEND == "redis":
        from registry.redis import RedisRegistry

        return RedisRegistry(config)
    if config.REGISTRY_BACKEND == "postgresql":
        from registry.postgres import PostgresRegistry

        return PostgresRegistry(config)
    raise ValueError("REGISTRY_BACKEND must be redis or postgresql")


# Keep the existing verifier entrypoints while owning connections on an instance.
backend = create_registry(settings)
setup = backend.setup
close = backend.close
consume = backend.consume
