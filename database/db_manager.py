"""SQLite persistence. Stores only ciphertext for sensitive fields; all SQL is parameterized."""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from database.models import EncryptedCredential, VaultConfig

_SCHEMA = """
CREATE TABLE IF NOT EXISTS vault_config (
    id                 INTEGER PRIMARY KEY CHECK (id = 1),
    salt               BLOB    NOT NULL,
    kdf_algorithm      TEXT    NOT NULL,
    kdf_iterations     INTEGER NOT NULL,
    verification_token BLOB    NOT NULL,
    created_at         TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS credentials (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    website_name BLOB NOT NULL,
    url          BLOB NOT NULL,
    username     BLOB NOT NULL,
    password     BLOB NOT NULL,
    notes        BLOB NOT NULL,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

_CRED_COLUMNS = "id, website_name, url, username, password, notes, created_at, updated_at"


class VaultAlreadyInitializedError(Exception):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DatabaseManager:
    def __init__(self, path: Path | str) -> None:
        self._conn = sqlite3.connect(str(path))
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA secure_delete = ON")  # overwrite deleted ciphertext pages
        with self._conn:
            self._conn.executescript(_SCHEMA)

    def close(self) -> None:
        self._conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Commit on success, roll back everything on exception."""
        with self._conn:
            yield self._conn

    # --- vault configuration -------------------------------------------------
    def get_vault_config(self) -> VaultConfig | None:
        row = self._conn.execute(
            "SELECT salt, kdf_algorithm, kdf_iterations, verification_token, created_at "
            "FROM vault_config WHERE id = 1"
        ).fetchone()
        return VaultConfig(*row) if row else None

    def save_vault_config(self, config: VaultConfig) -> None:
        try:
            with self.transaction() as conn:
                conn.execute(
                    "INSERT INTO vault_config (id, salt, kdf_algorithm, kdf_iterations, "
                    "verification_token, created_at) VALUES (1, ?, ?, ?, ?, ?)",
                    (config.salt, config.kdf_algorithm, config.kdf_iterations,
                     config.verification_token, config.created_at),
                )
        except sqlite3.IntegrityError as exc:
            raise VaultAlreadyInitializedError("Un coffre existe déjà.") from exc

    def replace_vault_config(self, conn: sqlite3.Connection, config: VaultConfig) -> None:
        """Used inside a caller-managed transaction (master password change)."""
        conn.execute(
            "UPDATE vault_config SET salt = ?, kdf_algorithm = ?, kdf_iterations = ?, "
            "verification_token = ? WHERE id = 1",
            (config.salt, config.kdf_algorithm, config.kdf_iterations, config.verification_token),
        )

    # --- credentials ---------------------------------------------------------
    def insert_credential(self, cred: EncryptedCredential) -> int:
        now = _now()
        with self.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO credentials (website_name, url, username, password, notes, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (cred.website_name, cred.url, cred.username, cred.password, cred.notes, now, now),
            )
        return int(cur.lastrowid)

    def update_credential(self, cred: EncryptedCredential, conn: sqlite3.Connection | None = None) -> bool:
        sql = ("UPDATE credentials SET website_name = ?, url = ?, username = ?, password = ?, "
               "notes = ?, updated_at = ? WHERE id = ?")
        params = (cred.website_name, cred.url, cred.username, cred.password, cred.notes,
                  _now(), cred.id)
        if conn is not None:
            return conn.execute(sql, params).rowcount == 1
        with self.transaction() as tx:
            return tx.execute(sql, params).rowcount == 1

    def delete_credential(self, credential_id: int) -> bool:
        with self.transaction() as conn:
            return conn.execute("DELETE FROM credentials WHERE id = ?", (credential_id,)).rowcount == 1

    def get_credential(self, credential_id: int) -> EncryptedCredential | None:
        row = self._conn.execute(
            f"SELECT {_CRED_COLUMNS} FROM credentials WHERE id = ?", (credential_id,)
        ).fetchone()
        return EncryptedCredential(*row) if row else None

    def list_credentials(self) -> list[EncryptedCredential]:
        rows = self._conn.execute(f"SELECT {_CRED_COLUMNS} FROM credentials ORDER BY id").fetchall()
        return [EncryptedCredential(*row) for row in rows]

    def count_credentials(self) -> int:
        return int(self._conn.execute("SELECT COUNT(*) FROM credentials").fetchone()[0])

    # --- non-sensitive settings ---------------------------------------------
    def get_setting(self, key: str) -> str | None:
        row = self._conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None

    def set_setting(self, key: str, value: str) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
