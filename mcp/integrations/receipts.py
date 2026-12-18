import asyncio
import sqlite3
import time
from contextlib import closing
from pathlib import Path


class ReceiptStore:
    def __init__(self, path: str | Path):
        self.path = path

    def received(self, transaction_id: str) -> bool:
        try:
            with closing(
                sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, timeout=0.1)
            ) as connection:
                return (
                    connection.execute(
                        "SELECT 1 FROM receipts WHERE reference=? LIMIT 1",
                        (transaction_id,),
                    ).fetchone()
                    is not None
                )
        except sqlite3.OperationalError:
            return False

    async def wait_for_callback(
        self, transaction_id: str, result: dict, get_status
    ) -> dict:
        deadline = time.monotonic() + 10
        while result["status"] in {"processing", "unknown"}:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                received = await asyncio.wait_for(
                    asyncio.to_thread(self.received, transaction_id), remaining
                )
            except TimeoutError:
                break
            if received:
                break
            await asyncio.sleep(min(1, max(0, deadline - time.monotonic())))
        status = await get_status(transaction_id)
        if status["status"] == "unknown" and result["status"] == "processing":
            return result
        return status

    def store(self, reference: str, raw: bytes) -> None:
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS receipts (id INTEGER PRIMARY KEY, reference TEXT NOT NULL, body BLOB NOT NULL, received_at TEXT DEFAULT CURRENT_TIMESTAMP)"
            )
            connection.execute(
                "INSERT INTO receipts (reference, body) VALUES (?, ?)", (reference, raw)
            )
