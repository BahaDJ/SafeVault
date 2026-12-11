"""Data containers. Encrypted* models hold ciphertext; Credential holds plaintext in memory only."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VaultConfig:
    salt: bytes
    kdf_algorithm: str
    kdf_iterations: int
    verification_token: bytes
    created_at: str


@dataclass(frozen=True)
class EncryptedCredential:
    id: int | None
    website_name: bytes
    url: bytes
    username: bytes
    password: bytes
    notes: bytes
    created_at: str = ""
    updated_at: str = ""


@dataclass
class Credential:
    """Decrypted credential. Must never be written to disk or logged."""

    id: int | None
    website_name: str
    url: str
    username: str
    password: str
    notes: str = ""
    created_at: str = ""
    updated_at: str = ""

    def __repr__(self) -> str:  # keep secrets out of tracebacks/log output
        return f"Credential(id={self.id})"
