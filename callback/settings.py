import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"), encoding="utf-8-sig")

CALLBACK_DB_PATH = os.getenv(
    "CALLBACK_DB_PATH", str(Path.home() / "AppData/Local/ztrv/callbacks.sqlite")
)
CALLBACK_PATH = os.getenv("CALLBACK_PATH", "/brick/callback")
