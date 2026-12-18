import asyncio
import logging

import settings
import uvicorn
from app import build_http_app


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    config = uvicorn.Config(
        build_http_app(),
        host=settings.SERVER_HOST,
        port=settings.SERVER_PORT,
        log_level="info",
    )
    await uvicorn.Server(config).serve()


if __name__ == "__main__":
    asyncio.run(main())
