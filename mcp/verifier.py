import hashlib
import json
import re
import secrets
import time
from datetime import datetime, timedelta, timezone

import jwt
import registry
import settings

ALGORITHM = "HS256"
signing_key = settings.MANDATE_SIGNING_KEY

PAYMENT_PATH = "/v2/payments/gs/disbursements"


def validate_payment(amount: int, bank_code: str, destination: str) -> None:
    if type(amount) is not int or amount < 10000:
        raise ValueError("amount must be an integer of at least 10000 rupiah")
    if not isinstance(bank_code, str) or not re.fullmatch(
        r"[A-Z0-9_]{1,64}", bank_code
    ):
        raise ValueError("bank_code must be a canonical bank code")
    if not isinstance(destination, str) or not re.fullmatch(
        r"[0-9]{1,32}", destination
    ):
        raise ValueError("destination must contain digits only")


def context_hash(
    transaction_id: str,
    amount: int,
    bank_code: str,
    destination: str,
    *,
    agent_id: str | None = None,
) -> str:
    """Bind the trusted caller, destination service, action and payment values."""
    bahan = json.dumps(
        [
            transaction_id,
            agent_id if agent_id is not None else settings.AGENT_ID,
            settings.BRICK_BASE_URL,
            PAYMENT_PATH,
            settings.REGISTRY_BACKEND,
            str(amount),
            bank_code,
            destination,
        ],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(bahan.encode()).hexdigest()


async def setup() -> None:
    await registry.setup()


async def close() -> None:
    await registry.close()


async def issue_nonce(
    amount: int, bank_code: str, destination: str, *, agent_id: str | None = None
) -> dict:
    """Issue a mandate without recording unused nonces in the registry."""
    validate_payment(amount, bank_code, destination)
    transaction_id = f"demo-{secrets.token_hex(8)}"
    issued_at = int(time.time())
    expires_at = issued_at + settings.NONCE_WINDOW_SECONDS

    mandate = jwt.encode(
        {
            "jti": secrets.token_hex(16),
            "tid": transaction_id,
            "ctx": context_hash(
                transaction_id, amount, bank_code, destination, agent_id=agent_id
            ),
            "iat": issued_at,
            "exp": expires_at,
        },
        signing_key,
        algorithm=ALGORITHM,
    )

    return {
        "transaction_id": transaction_id,
        "nonce": mandate,
        "expires_at": datetime.fromtimestamp(
            expires_at, timezone(timedelta(hours=7))
        ).isoformat(),
        "window_seconds": settings.NONCE_WINDOW_SECONDS,
    }


async def verify(
    nonce: str,
    transaction_id: str,
    amount: int,
    bank_code: str,
    destination: str,
    *,
    agent_id: str | None = None,
    nonce_registry=None,
) -> dict:
    """Lan Algorithm 1: signature, freshness, context, SetNX, authorization."""
    if not isinstance(nonce, str) or not 0 < len(nonce) <= 4096:
        return {"decision": "unknown"}
    try:
        isi = jwt.decode(
            nonce,
            signing_key,
            algorithms=[ALGORITHM],
            options={
                "require": ["jti", "tid", "ctx", "iat", "exp"],
                "verify_exp": False,
                "verify_iat": False,
            },
        )
    except (jwt.InvalidTokenError, ValueError, TypeError, RecursionError):
        return {"decision": "unknown"}

    now = time.time()
    if type(isi["iat"]) is not int or type(isi["exp"]) is not int:
        return {"decision": "unknown"}
    if isi["iat"] > now or isi["exp"] < isi["iat"]:
        return {"decision": "unknown"}
    if now - isi["iat"] > settings.NONCE_WINDOW_SECONDS or now > isi["exp"]:
        return {"decision": "expired"}
    if any(
        not isinstance(isi[field], str) or not isi[field]
        for field in ("jti", "tid", "ctx")
    ):
        return {"decision": "unknown"}
    if not re.fullmatch(r"[a-f0-9]{32}", isi["jti"]) or not re.fullmatch(
        r"[a-f0-9]{64}", isi["ctx"]
    ):
        return {"decision": "unknown"}

    if isi["tid"] != transaction_id:
        return {"decision": "unknown"}
    try:
        validate_payment(amount, bank_code, destination)
    except ValueError:
        return {"decision": "context_mismatch"}
    if not secrets.compare_digest(
        isi["ctx"],
        context_hash(transaction_id, amount, bank_code, destination, agent_id=agent_id),
    ):
        return {"decision": "context_mismatch"}
    selected_registry = registry if nonce_registry is None else nonce_registry
    start = time.perf_counter()
    try:
        acquired = await selected_registry.consume(
            isi["jti"], settings.NONCE_WINDOW_SECONDS
        )
    except registry.ERRORS:
        return {
            "decision": "registry_unavailable",
            "registry_latency_ms": (time.perf_counter() - start) * 1000,
        }
    elapsed_ms = (time.perf_counter() - start) * 1000
    if not acquired:
        return {"decision": "consumed", "registry_latency_ms": elapsed_ms}
    now = time.time()
    if now - isi["iat"] > settings.NONCE_WINDOW_SECONDS or now > isi["exp"]:
        return {"decision": "expired", "registry_latency_ms": elapsed_ms}
    return {
        "decision": "accepted",
        "registry_latency_ms": elapsed_ms,
        "authorization_expires_at": min(
            isi["exp"], isi["iat"] + settings.NONCE_WINDOW_SECONDS
        ),
    }


async def decide(
    nonce: str,
    transaction_id: str,
    amount: int,
    bank_code: str,
    destination: str,
    *,
    agent_id: str | None = None,
) -> str:
    result = await verify(
        nonce, transaction_id, amount, bank_code, destination, agent_id=agent_id
    )
    return result["decision"]
