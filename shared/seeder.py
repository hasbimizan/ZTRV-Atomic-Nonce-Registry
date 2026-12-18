"""Initialize local SQLite files without replacing existing records."""

import argparse
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RECEIPTS_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS receipts (id INTEGER PRIMARY KEY, "
    "reference TEXT NOT NULL, body BLOB NOT NULL, "
    "received_at TEXT DEFAULT CURRENT_TIMESTAMP)"
)


def seed_banks(destination: Path) -> int:
    seed = (ROOT / "mcp/banks.sql").read_text(encoding="utf-8")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        descriptor, temporary = tempfile.mkstemp(
            prefix="banks-", suffix=".sqlite", dir=destination.parent
        )
        os.close(descriptor)
        temporary_path = Path(temporary)
        try:
            with closing(sqlite3.connect(temporary_path)) as connection:
                connection.executescript(seed)
                if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("Bank database integrity check failed")
            temporary_path.replace(destination)
        finally:
            temporary_path.unlink(missing_ok=True)
    with closing(sqlite3.connect(destination)) as connection:
        return connection.execute("SELECT COUNT(*) FROM banks").fetchone()[0]


def seed_callbacks(destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(destination)) as connection, connection:
        connection.execute(RECEIPTS_SCHEMA)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--banks", type=Path, default=ROOT / "mcp/banks.sqlite")
    parser.add_argument("--callbacks", type=Path)
    arguments = parser.parse_args()
    print(f"banks={seed_banks(arguments.banks)}")
    if arguments.callbacks is not None:
        seed_callbacks(arguments.callbacks)
        print("callback_schema_ready")


if __name__ == "__main__":
    main()
