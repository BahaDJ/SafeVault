"""Authenticated encryption of vault fields with Fernet.

Fernet = AES-128-CBC + HMAC-SHA256 (encrypt-then-MAC) with a random IV per token.
"""
from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken


class DecryptionError(Exception):
    """Raised when a token cannot be authenticated/decrypted (wrong key or tampering)."""


class VaultCipher:
    """Encrypts and decrypts text with a key derived from the master password."""

    def __init__(self, key: bytes) -> None:
        self._fernet = Fernet(key)

    def encrypt(self, plaintext: str) -> bytes:
        return self._fernet.encrypt(plaintext.encode("utf-8"))

    def decrypt(self, token: bytes) -> str:
        try:
            return self._fernet.decrypt(token).decode("utf-8")
        except (InvalidToken, TypeError, ValueError) as exc:
            # Never include the token or key in the message.
            raise DecryptionError("Impossible de déchiffrer les données (clé invalide ou données altérées).") from exc
