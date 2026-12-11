"""Credential CRUD + search. Encrypts before persistence, decrypts only while unlocked.

No plaintext cache is kept: every read decrypts from the database, so locking the
vault (dropping the key) immediately removes access through this service.
"""
from __future__ import annotations

import logging
from urllib.parse import urlparse

from database.db_manager import DatabaseManager
from database.models import Credential, EncryptedCredential
from services.vault_service import VaultService

logger = logging.getLogger(__name__)

MAX_FIELD_LENGTH = {"website_name": 200, "url": 2048, "username": 320, "password": 1024, "notes": 5000}


class CredentialNotFoundError(Exception):
    pass


def validate_credential(cred: Credential) -> list[str]:
    """Return French validation errors (empty list = valid)."""
    errors = []
    if not cred.website_name.strip():
        errors.append("Le nom du site est obligatoire.")
    if not cred.username.strip():
        errors.append("L'identifiant ou l'e-mail est obligatoire.")
    if not cred.password:
        errors.append("Le mot de passe est obligatoire.")
    if cred.url.strip():
        parsed = urlparse(cred.url.strip() if "://" in cred.url else "https://" + cred.url.strip())
        if parsed.scheme not in ("http", "https") or "." not in parsed.netloc or " " in cred.url.strip():
            errors.append("L'URL n'est pas valide (exemple : https://exemple.com).")
    for field, limit in MAX_FIELD_LENGTH.items():
        if len(getattr(cred, field)) > limit:
            errors.append(f"Le champ « {field} » dépasse {limit} caractères.")
    return errors


class CredentialService:
    def __init__(self, db: DatabaseManager, vault: VaultService) -> None:
        self._db = db
        self._vault = vault

    def _encrypt(self, cred: Credential) -> EncryptedCredential:
        c = self._vault.cipher  # raises VaultLockedError when locked
        return EncryptedCredential(
            id=cred.id,
            website_name=c.encrypt(cred.website_name.strip()),
            url=c.encrypt(cred.url.strip()),
            username=c.encrypt(cred.username.strip()),
            password=c.encrypt(cred.password),
            notes=c.encrypt(cred.notes),
        )

    def _decrypt(self, row: EncryptedCredential) -> Credential:
        c = self._vault.cipher
        return Credential(
            id=row.id,
            website_name=c.decrypt(row.website_name),
            url=c.decrypt(row.url),
            username=c.decrypt(row.username),
            password=c.decrypt(row.password),
            notes=c.decrypt(row.notes),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _validated(self, cred: Credential) -> Credential:
        errors = validate_credential(cred)
        if errors:
            raise ValueError("\n".join(errors))
        return cred

    # --- CRUD ----------------------------------------------------------------
    def add(self, cred: Credential) -> int:
        new_id = self._db.insert_credential(self._encrypt(self._validated(cred)))
        logger.info("Credential created (id=%d).", new_id)
        return new_id

    def get(self, credential_id: int) -> Credential:
        self._vault.cipher  # fail fast when locked
        row = self._db.get_credential(credential_id)
        if row is None:
            raise CredentialNotFoundError("Ce compte n'existe plus.")
        return self._decrypt(row)

    def update(self, cred: Credential) -> None:
        if cred.id is None or not self._db.update_credential(self._encrypt(self._validated(cred))):
            raise CredentialNotFoundError("Ce compte n'existe plus.")
        logger.info("Credential updated (id=%d).", cred.id)

    def delete(self, credential_id: int) -> None:
        self._vault.cipher
        if not self._db.delete_credential(credential_id):
            raise CredentialNotFoundError("Ce compte n'existe plus.")
        logger.info("Credential deleted (id=%d).", credential_id)

    def list_all(self) -> list[Credential]:
        self._vault.cipher
        creds = [self._decrypt(row) for row in self._db.list_credentials()]
        return sorted(creds, key=lambda c: c.website_name.casefold())

    def count(self) -> int:
        self._vault.cipher
        return self._db.count_credentials()

    def recent(self, limit: int = 5) -> list[Credential]:
        return sorted(self.list_all(), key=lambda c: (c.created_at, c.id or 0), reverse=True)[:limit]

    def search(self, query: str) -> list[Credential]:
        """Case-insensitive search on decrypted name, URL and username (in memory only)."""
        needle = query.strip().casefold()
        creds = self.list_all()
        if not needle:
            return creds
        return [c for c in creds if any(needle in f.casefold() for f in (c.website_name, c.url, c.username))]
