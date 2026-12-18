import logging
from collections.abc import Awaitable, Callable
from typing import Protocol


class PaymentGateway(Protocol):
    async def inquire(self, bank_code: str, account_number: str) -> dict: ...
    async def pay(
        self,
        transaction_id: str,
        amount: int,
        bank_code: str,
        account_number: str,
        *,
        account_holder: str,
        expires_at: float | None = None,
    ) -> dict: ...
    async def wait_for_callback(self, transaction_id: str, result: dict) -> dict: ...
    async def find_banks(self, bank_name: str) -> list: ...
    async def get_status(self, transaction_id: str) -> dict: ...
    async def download_transfer_proof(self, transaction_id: str) -> bytes: ...


class MandateVerifier(Protocol):
    def validate_payment(
        self, amount: int, bank_code: str, destination: str
    ) -> None: ...
    async def issue_nonce(
        self,
        amount: int,
        bank_code: str,
        destination: str,
        *,
        agent_id: str | None = None,
    ) -> dict: ...
    async def verify(
        self,
        nonce: str,
        transaction_id: str,
        amount: int,
        bank_code: str,
        destination: str,
        *,
        agent_id: str | None = None,
    ) -> dict: ...


class PaymentService:
    def __init__(self, gateway: PaymentGateway, verifier: MandateVerifier):
        self.gateway = gateway
        self.verifier = verifier

    async def request_payment_authorization(
        self,
        amount: int,
        bank_code: str,
        destination: str,
        *,
        agent_id: str,
        confirm: Callable[[int, str, str, str], Awaitable[str]],
    ) -> dict:
        self.verifier.validate_payment(amount, bank_code, destination)
        inquiry = await self.gateway.inquire(bank_code, destination)
        if inquiry.get("status") != "SUCCESS":
            return {
                "decision": "recipient_unverified",
                "reason": inquiry.get("status", "UNKNOWN"),
            }
        decision = await confirm(
            amount, bank_code, destination, inquiry["account_holder"]
        )
        if decision != "confirmed":
            return {"decision": decision}
        return await self.verifier.issue_nonce(
            amount, bank_code, destination, agent_id=agent_id
        )

    async def execute_payment(
        self,
        transaction_id: str,
        nonce: str,
        amount: int,
        bank_code: str,
        destination: str,
        *,
        agent_id: str,
    ) -> dict:
        result = await self.verifier.verify(
            nonce, transaction_id, amount, bank_code, destination, agent_id=agent_id
        )
        if result["decision"] != "accepted":
            result["payment"] = None
            return result
        expires_at = result.pop("authorization_expires_at")
        inquiry = await self.gateway.inquire(bank_code, destination)
        if inquiry.get("status") != "SUCCESS":
            result["payment"] = {"status": "unknown", "reason": "recipient_unverified"}
            return result
        result["payment"] = await self.gateway.pay(
            transaction_id=transaction_id,
            amount=amount,
            bank_code=bank_code,
            account_number=destination,
            account_holder=inquiry["account_holder"],
            expires_at=expires_at,
        )
        if result["payment"].get("reason") != "authorization_expired":
            result["payment"] = await self.gateway.wait_for_callback(
                transaction_id, result["payment"]
            )
        logging.getLogger(__name__).info(
            "payment transaction=%s status=%s",
            transaction_id,
            result["payment"]["status"],
        )
        return result
