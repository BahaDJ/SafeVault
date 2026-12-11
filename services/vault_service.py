"""Vault lifecycle: creation, unlock, lock, master password change, key lifetime."""
from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timezone

from app.config import KDF_ALGORITHM, KDF_ITERATIONS, MASTER_PASSWORD_MIN_LENGTH
from database.db_manager import DatabaseManager, VaultAlreadyInitializedError
from database.models import EncryptedCredential, VaultConfig
from security.encryption import VaultCipher
from security.key_derivation import derive_key, generate_salt
from security.vault_auth import create_verification_token, verify_token

logger = logging.getLogger(__name__)


class VaultLockedError(Exception):
    """Raised when sensitive data is requested while the vault is locked."""


class AuthenticationError(Exception):
    pass


def validate_new_master_password(password: str, confirmation: str) -> list[str]:
    """Return French validation errors (empty list = valid)."""
    errors = []
    if len(password) < MASTER_PASSWORD_MIN_LENGTH:
        errors.append(f"Le mot de passe maître doit contenir au moins {MASTER_PASSWORD_MIN_LENGTH} caractères.")
    if password != confirmation:
        errors.append("Les deux mots de passe ne correspondent pas.")
    return errors


class VaultService:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db
        self._cipher: VaultCipher | None = None
        self._failed_attempts = 0
        self._lock_listeners: list[Callable[[], None]] = []

    # --- state ---------------------------------------------------------------
    def is_initialized(self) -> bool:
        return self._db.get_vault_config() is not None

    @property
    def is_unlocked(self) -> bool:
        return self._cipher is not None

    @property
    def cipher(self) -> VaultCipher:
        if self._cipher is None:
            raise VaultLockedError("Le coffre est verrouillé.")
        return self._cipher

    @property
    def failed_attempts(self) -> int:
        return self._failed_attempts

    def retry_delay_seconds(self) -> int:
        """Back-off after repeated failures: 0 for the first 3, then 2, 4, 8 … max 60 s."""
        if self._failed_attempts < 3:
            return 0
        return min(2 ** (self._failed_attempts - 2), 60)

    def add_lock_listener(self, callback: Callable[[], None]) -> None:
        self._lock_listeners.append(callback)

    # --- lifecycle -----------------------------------------------------------
    @staticmethod
    def _build_config(master_password: str, created_at: str) -> tuple[VaultConfig, VaultCipher]:
        salt = generate_salt()
        cipher = VaultCipher(derive_key(master_password, salt, KDF_ITERATIONS))
        config = VaultConfig(salt, KDF_ALGORITHM, KDF_ITERATIONS, create_verification_token(cipher), created_at)
        return config, cipher

    def create_vault(self, master_password: str, confirmation: str) -> None:
        if self.is_initialized():
            raise VaultAlreadyInitializedError("Un coffre existe déjà.")
        errors = validate_new_master_password(master_password, confirmation)
        if errors:
            raise ValueError(" ".join(errors))
        config, cipher = self._build_config(master_password, datetime.now(timezone.utc).isoformat(timespec="seconds"))
        self._db.save_vault_config(config)
        self._cipher = cipher
        logger.info("Vault created and unlocked.")

    def unlock(self, master_password: str) -> None:
        config = self._db.get_vault_config()
        if config is None:
            raise AuthenticationError("Aucun coffre n'a été créé.")
        if config.kdf_algorithm != KDF_ALGORITHM:
            raise AuthenticationError("Algorithme de dérivation non pris en charge.")
        cipher = VaultCipher(derive_key(master_password, config.salt, config.kdf_iterations)) if master_password else None
        if cipher is None or not verify_token(cipher, config.verification_token):
            self._failed_attempts += 1
            logger.warning("Unlock failed (attempt %d).", self._failed_attempts)
            raise AuthenticationError("Mot de passe maître incorrect.")
        self._failed_attempts = 0
        self._cipher = cipher
        logger.info("Vault unlocked.")

    def lock(self) -> None:
        was_unlocked = self._cipher is not None
        # Drop our only reference to the key; Python cannot guarantee memory is wiped.
        self._cipher = None
        if was_unlocked:
            logger.info("Vault locked.")
            for callback in self._lock_listeners:
                callback()

    def change_master_password(self, current: str, new: str, confirmation: str) -> None:
        """Re-encrypt every entry under a new salt/key in a single transaction."""
        old_cipher = self.cipher
        config = self._db.get_vault_config()
        if config is None:
            raise AuthenticationError("Aucun coffre n'a été créé.")
        if not verify_token(VaultCipher(derive_key(current, config.salt, config.kdf_iterations)), config.verification_token):
            raise AuthenticationError("Mot de passe maître actuel incorrect.")
        errors = validate_new_master_password(new, confirmation)
        if errors:
            raise ValueError(" ".join(errors))
        new_config, new_cipher = self._build_config(new, config.created_at)

        def reencrypt(token: bytes) -> bytes:
            return new_cipher.encrypt(old_cipher.decrypt(token))

        with self._db.transaction() as conn:
            for row in self._db.list_credentials():
                self._db.update_credential(
                    EncryptedCredential(row.id, *(reencrypt(t) for t in
                                                  (row.website_name, row.url, row.username, row.password, row.notes))),
                    conn,
                )
            self._db.replace_vault_config(conn, new_config)
        self._cipher = new_cipher
        logger.info("Master password changed; all entries re-encrypted.")
