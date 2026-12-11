"""Password-based key derivation (PBKDF2-HMAC-SHA256)."""
from __future__ import annotations

import base64
import secrets

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from app.config import KDF_ITERATIONS, KEY_SIZE_BYTES, SALT_SIZE_BYTES


def generate_salt(size: int = SALT_SIZE_BYTES) -> bytes:
    """Return a cryptographically secure random salt (OS CSPRNG)."""
    return secrets.token_bytes(size)


def derive_key(master_password: str, salt: bytes, iterations: int = KDF_ITERATIONS) -> bytes:
    """Derive a 32-byte key and return it URL-safe Base64 encoded, as Fernet expects.

    The result must never be persisted or logged.
    """
    if not master_password:
        raise ValueError("Master password must not be empty.")
    if len(salt) < SALT_SIZE_BYTES:
        raise ValueError("Salt is too short.")
    if iterations < 100_000:
        raise ValueError("Iteration count is too low.")
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=KEY_SIZE_BYTES,
        salt=salt,
        iterations=iterations,
    )
    return base64.urlsafe_b64encode(kdf.derive(master_password.encode("utf-8")))
