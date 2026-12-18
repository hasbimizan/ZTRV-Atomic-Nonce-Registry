import asyncio
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import quote

import httpx

from integrations.receipts import ReceiptStore

TRANSACTION_STATUSES = {"processing", "completed", "failed"}
BANK_DATABASE = Path(__file__).resolve().parents[1] / "banks.sqlite"


def search_banks(name: str) -> list[dict]:
    with closing(sqlite3.connect(BANK_DATABASE.as_uri() + "?mode=ro", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        connection.create_function("casefold", 1, str.casefold)
        rows = connection.execute(
            "SELECT bank_name, bank_code, aliases FROM banks "
            "WHERE instr(casefold(bank_name), ?) > 0 "
            "OR instr(casefold(bank_code), ?) > 0 "
            "OR instr(casefold(aliases), ?) > 0 ORDER BY position",
            (name, name, name),
        ).fetchall()
        return [dict(row) for row in rows]


class BrickGateway:
    def __init__(self, config, receipts: ReceiptStore):
        self.config = config
        self.receipts = receipts
        self.client: httpx.AsyncClient | None = None
        self.proof_lock = asyncio.Lock()

    async def download_transfer_proof(self, transaction_id: str) -> bytes:
        async with self.proof_lock:
            status = await self.get_status(transaction_id)
            if status.get("status") != "completed":
                raise ValueError("Transfer proof requires a completed transaction")
            directory = Path(self.config.TRANSFER_PROOF_PATH)
            destination = directory / (transaction_id + ".pdf")
            if destination.exists():
                return await asyncio.to_thread(destination.read_bytes)
            response = await self.request(
                "GET",
                "/v2/payments/gs/disbursements/proof/"
                + quote(status["gateway_id"], safe="")
                + "/download",
            )
            if response.status_code != 200 or not response.content.startswith(b"%PDF-"):
                raise RuntimeError("Brick transfer proof is unavailable")
            directory.mkdir(parents=True, exist_ok=True)
            temporary = destination.with_suffix(".tmp")
            try:
                await asyncio.to_thread(temporary.write_bytes, response.content)
                temporary.replace(destination)
            finally:
                temporary.unlink(missing_ok=True)
            return response.content

    async def find_banks(self, bank_name: str) -> list:
        """Search the published Brick Regular routing coverage snapshot."""
        name = bank_name.strip().casefold()
        if not name:
            return []
        return await asyncio.to_thread(search_banks, name)

    async def setup(self) -> None:
        if self.client is not None:
            raise RuntimeError("payment client is already initialized")
        self.client = httpx.AsyncClient(base_url=self.config.BRICK_BASE_URL, timeout=30)

    async def close(self) -> None:
        connection, self.client = self.client, None
        if connection is not None:
            await connection.aclose()

    async def request(
        self, method: str, path: str, *, expires_at: float | None = None, **kwargs
    ) -> httpx.Response:
        """Acquire a fresh single-request token before each Brick operation."""
        if self.client is None:
            raise RuntimeError("payment client is not initialized")
        response = await self.client.get(
            "/v2/payments/auth/token",
            auth=httpx.BasicAuth(
                self.config.BRICK_CLIENT_ID, self.config.BRICK_CLIENT_SECRET
            ),
        )
        if not response.is_success:
            raise RuntimeError("Brick authentication failed")
        body = response.json()
        data = body.get("data") if isinstance(body, dict) else None
        token = data.get("accessToken") if isinstance(data, dict) else None
        if not isinstance(token, str) or not token:
            raise RuntimeError("Brick returned no access token")
        if expires_at is not None and time.time() > expires_at:
            raise PermissionError("authorization_expired")
        return await self.client.request(
            method, path, headers={"publicAccessToken": "Bearer " + token}, **kwargs
        )

    def transaction_result(self, response: httpx.Response, reference: str) -> dict:
        result = {
            "status": "unknown",
            "gateway_id": "",
            "http_status": response.status_code,
        }
        try:
            body = response.json()
        except ValueError:
            return result
        if response.status_code != 200 or not isinstance(body, dict):
            result["reason"] = (
                "gateway_rejected"
                if response.status_code == 400
                else "gateway_unavailable"
            )
            return result
        data = body.get("data")
        attributes = data.get("attributes") if isinstance(data, dict) else None
        if not isinstance(data, dict) or not isinstance(attributes, dict):
            return result
        gateway_id = data.get("id")
        if not isinstance(gateway_id, str) or not gateway_id:
            return result
        status = attributes.get("status")
        if (
            attributes.get("referenceId") != reference
            or not isinstance(status, str)
            or status not in TRANSACTION_STATUSES
        ):
            return result
        result.update(status=status, gateway_id=gateway_id, reference_id=reference)
        return result

    async def inquire(self, bank_code: str, account_number: str) -> dict:
        try:
            response = await self.request(
                "GET",
                "/v2/payments/gs/bank-account-validation",
                params={"accountNumber": account_number, "bankShortCode": bank_code},
            )
            body = response.json()
            data = body.get("data") if isinstance(body, dict) else None
            if (
                response.is_success
                and isinstance(data, dict)
                and data.get("bankShortCode") == bank_code
                and data.get("accountNo") == account_number
            ):
                name = data.get("accountName")
                if isinstance(name, str) and name.strip():
                    return {"status": "SUCCESS", "account_holder": name}
        except (httpx.RequestError, ValueError, RuntimeError):
            return {"status": "UNKNOWN"}
        return {"status": "UNKNOWN"}

    async def pay(
        self,
        transaction_id: str,
        amount: int,
        bank_code: str,
        account_number: str,
        *,
        account_holder: str,
        expires_at: float | None = None,
    ) -> dict:
        payload = {
            "referenceId": transaction_id,
            "description": transaction_id,
            "amount": amount,
            "disbursementMethod": {
                "type": "bank_transfer",
                "bankShortCode": bank_code,
                "bankAccountNo": account_number,
                "bankAccountHolderName": account_holder,
            },
        }
        try:
            response = await self.request(
                "POST",
                "/v2/payments/gs/disbursements",
                expires_at=expires_at,
                json=payload,
            )
        except PermissionError:
            return {
                "status": "unknown",
                "reason": "authorization_expired",
                "gateway_id": "",
                "http_status": None,
            }
        except (httpx.RequestError, ValueError, RuntimeError):
            return {
                "status": "unknown",
                "reason": "gateway_unavailable",
                "gateway_id": "",
                "http_status": None,
            }
        return self.transaction_result(response, transaction_id)

    async def get_status(self, transaction_id: str) -> dict:
        try:
            response = await self.request(
                "GET",
                "/v2/payments/gs/disbursements/transaction",
                params={"referenceId": transaction_id},
            )
        except (httpx.RequestError, ValueError, RuntimeError):
            return {"status": "unknown", "gateway_id": "", "http_status": None}
        return self.transaction_result(response, transaction_id)

    async def wait_for_callback(self, transaction_id: str, result: dict) -> dict:
        return await self.receipts.wait_for_callback(
            transaction_id, result, self.get_status
        )
