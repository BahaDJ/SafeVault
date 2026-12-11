import sqlite3

import pytest

from database.db_manager import VaultAlreadyInitializedError
from database.models import EncryptedCredential, VaultConfig


def _enc(**overrides):
    fields = dict(id=None, website_name=b"ws", url=b"u", username=b"us", password=b"pw", notes=b"n")
    fields.update(overrides)
    return EncryptedCredential(**fields)


def _config():
    return VaultConfig(b"s" * 16, "PBKDF2-HMAC-SHA256", 600_000, b"token", "2026-01-01")


def test_vault_config_persist_and_no_reinit(db):
    assert db.get_vault_config() is None
    db.save_vault_config(_config())
    assert db.get_vault_config() == _config()
    with pytest.raises(VaultAlreadyInitializedError):
        db.save_vault_config(_config())


def test_crud(db):
    cid = db.insert_credential(_enc())
    assert db.get_credential(cid).password == b"pw"
    assert db.update_credential(_enc(id=cid, password=b"pw2"))
    assert db.get_credential(cid).password == b"pw2"
    assert db.count_credentials() == 1
    assert db.delete_credential(cid)
    assert db.get_credential(cid) is None
    assert not db.delete_credential(cid)


def test_sql_injection_is_stored_as_data(db):
    payload = b"x'); DROP TABLE credentials; --"
    cid = db.insert_credential(_enc(website_name=payload))
    assert db.get_credential(cid).website_name == payload
    assert db.get_credential("1 OR 1=1") is None  # type: ignore[arg-type]
    assert db.count_credentials() == 1


def test_transaction_rolls_back_on_error(db):
    db.insert_credential(_enc())
    with pytest.raises(RuntimeError):
        with db.transaction() as conn:
            conn.execute("DELETE FROM credentials")
            raise RuntimeError("boom")
    assert db.count_credentials() == 1


def test_settings(db):
    assert db.get_setting("k") is None
    db.set_setting("k", "1")
    db.set_setting("k", "2")
    assert db.get_setting("k") == "2"


def test_schema_has_no_plaintext_password_column(db_path, db):
    cols = [r[1] for r in sqlite3.connect(db_path).execute("PRAGMA table_info(vault_config)")]
    assert "master_password" not in cols and "key" not in cols
