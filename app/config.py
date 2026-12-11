"""Application-wide constants and paths. Contains no secrets."""
from __future__ import annotations

import logging
import os
from pathlib import Path

APP_NAME = "SafeVault"
APP_TITLE = "SafeVault — Gestionnaire de mots de passe sécurisé"
APP_VERSION = "1.0.0"

# Cryptographic parameters (OWASP 2023 recommendation for PBKDF2-HMAC-SHA256).
KDF_ALGORITHM = "PBKDF2-HMAC-SHA256"
KDF_ITERATIONS = 600_000
SALT_SIZE_BYTES = 16
KEY_SIZE_BYTES = 32

MASTER_PASSWORD_MIN_LENGTH = 12

# User-adjustable defaults (stored in the database settings table).
DEFAULT_AUTO_LOCK_MINUTES = 5
DEFAULT_CLIPBOARD_CLEAR_SECONDS = 20


def data_dir() -> Path:
    """Vault location. Kept in %LOCALAPPDATA% (not the project folder) so it is
    never picked up by OneDrive/Git sync."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    path = Path(base) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def database_path() -> Path:
    return data_dir() / "safevault.db"


def setup_logging(log_file: Path | None = None) -> None:
    """Log operational events only. Callers must never pass secrets to the logger."""
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    handlers.append(logging.FileHandler(log_file or data_dir() / "safevault.log", encoding="utf-8"))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )
