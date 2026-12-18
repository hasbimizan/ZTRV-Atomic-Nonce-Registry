import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"), encoding="utf-8-sig")

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
REGISTRY_BACKEND = os.getenv("REGISTRY_BACKEND", "redis")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_USER = os.getenv("POSTGRES_USER", "ztrv_registry")
POSTGRES_PASSWORD = os.getenv("POSTGRES_APP_PASSWORD", "")
NONCE_WINDOW_SECONDS = int(os.getenv("NONCE_WINDOW_SECONDS", "60"))
BRICK_BASE_URL = os.getenv("BRICK_BASE_URL", "https://sandbox.onebrick.io")
BRICK_CLIENT_ID = os.getenv("BRICK_CLIENT_ID", "")
BRICK_CLIENT_SECRET = os.getenv("BRICK_CLIENT_SECRET", "")
SERVER_HOST = os.getenv("SERVER_HOST", "127.0.0.1")
SERVER_PORT = int(os.getenv("SERVER_PORT", "18000"))
MANDATE_SIGNING_KEY = os.getenv("MANDATE_SIGNING_KEY", "")
MCP_TOKEN = os.getenv("MCP_TOKEN", "")
AGENT_ID = os.getenv("AGENT_ID", "telegram-payment-agent")
TRANSFER_PROOF_PATH = os.getenv("TRANSFER_PROOF_PATH", "/proofs")
CALLBACK_DB_PATH = os.getenv(
    "CALLBACK_DB_PATH", str(Path.home() / "AppData/Local/ztrv/callbacks.sqlite")
)



def validate() -> None:
    if REGISTRY_BACKEND not in {"redis", "postgresql"}:
        raise ValueError("REGISTRY_BACKEND must be redis or postgresql")
    if REGISTRY_BACKEND == "postgresql" and not POSTGRES_PASSWORD:
        raise ValueError("PostgreSQL password is required")
    if NONCE_WINDOW_SECONDS <= 0:
        raise ValueError("nonce window must be positive")
    if BRICK_BASE_URL != "https://sandbox.onebrick.io":
        raise ValueError("BRICK_BASE_URL must use the approved sandbox")
    if not 1 <= SERVER_PORT <= 65535 or not AGENT_ID:
        raise ValueError("server port and agent identity must be valid")
    if len(MANDATE_SIGNING_KEY.encode()) < 32:
        raise ValueError("MANDATE_SIGNING_KEY must contain at least 32 bytes")
    if not MCP_TOKEN:
        raise ValueError("MCP_TOKEN is required")
    if not BRICK_CLIENT_ID or not BRICK_CLIENT_SECRET:
        raise ValueError("Brick client credentials are required")
