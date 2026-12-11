"""Master password verification via an encrypted, fixed verification token."""
from __future__ import annotations

import hmac

from security.encryption import DecryptionError, VaultCipher

VERIFICATION_PLAINTEXT = "SafeVault-verification-token-v1"


def create_verification_token(cipher: VaultCipher) -> bytes:
    return cipher.encrypt(VERIFICATION_PLAINTEXT)


def verify_token(cipher: VaultCipher, token: bytes) -> bool:
    """True only if the token authenticates under this key and holds the expected value."""
    try:
        plaintext = cipher.decrypt(token)
    except DecryptionError:
        return False
    return hmac.compare_digest(plaintext.encode(), VERIFICATION_PLAINTEXT.encode())
