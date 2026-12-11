import logging
import sqlite3

import pytest

from database.models import Credential
from services.credential_service import CredentialNotFoundError
from services.vault_service import AuthenticationError, VaultLockedError
from tests.conftest import TEST_MASTER

# Fake, test-only values.
SITE, URL, USER, PWD, NOTE = "ExempleBanque", "https://banque.exemple.test", "alice@exemple.test", "Fake-Pass-Xy9!", "note-fictive"


def _cred(**overrides):
    fields = dict(id=None, website_name=SITE, url=URL, username=USER, password=PWD, notes=NOTE)
    fields.update(overrides)
    return Credential(**fields)


def test_crud_round_trip(credentials):
    cid = credentials.add(_cred())
    got = credentials.get(cid)
    assert (got.website_name, got.url, got.username, got.password, got.notes) == (SITE, URL, USER, PWD, NOTE)
    got.password = "Fake-Changed-77!"
    credentials.update(got)
    assert credentials.get(cid).password == "Fake-Changed-77!"
    assert credentials.count() == 1
    credentials.delete(cid)
    with pytest.raises(CredentialNotFoundError):
        credentials.get(cid)


def test_no_plaintext_in_sqlite(credentials, db_path):
    credentials.add(_cred())
    raw = db_path.read_bytes()
    for secret in (SITE, URL, USER, PWD, NOTE):
        assert secret.encode() not in raw
    row = sqlite3.connect(db_path).execute("SELECT website_name, password FROM credentials").fetchone()
    assert row[0].startswith(b"gAAAA") and row[1].startswith(b"gAAAA")  # Fernet tokens


def test_no_plaintext_after_update_and_delete(credentials, db_path):
    cid = credentials.add(_cred())
    got = credentials.get(cid)
    got.password = "Fake-Other-55!"
    credentials.update(got)
    credentials.delete(cid)
    raw = db_path.read_bytes()
    assert b"Fake-Other-55!" not in raw and PWD.encode() not in raw


@pytest.mark.parametrize("bad", [
    dict(website_name=" "), dict(username=""), dict(password=""), dict(url="pas une url"), dict(notes="x" * 6000),
])
def test_validation(credentials, bad):
    with pytest.raises(ValueError):
        credentials.add(_cred(**bad))


def test_search_on_encrypted_storage(credentials):
    credentials.add(_cred())
    credentials.add(_cred(website_name="Courrier", url="mail.exemple.test", username="bob"))
    assert [c.website_name for c in credentials.search("banque")] == [SITE]
    assert [c.website_name for c in credentials.search("BOB")] == ["Courrier"]
    assert [c.website_name for c in credentials.search("mail.exemple")] == ["Courrier"]
    assert len(credentials.search("")) == 2
    assert credentials.search("introuvable") == []


def test_sql_injection_payload_is_plain_data(credentials):
    payload = "'; DROP TABLE credentials; --"
    cid = credentials.add(_cred(website_name=payload))
    assert credentials.get(cid).website_name == payload
    assert credentials.search(payload)[0].id == cid


def test_recent_order(credentials):
    ids = [credentials.add(_cred(website_name=f"Site{i}")) for i in range(7)]
    assert [c.id for c in credentials.recent(3)] == ids[::-1][:3]


def test_lock_removes_access(credentials, unlocked_vault):
    cid = credentials.add(_cred())
    unlocked_vault.lock()
    for call in (credentials.list_all, credentials.count, lambda: credentials.get(cid),
                 lambda: credentials.search("x"), lambda: credentials.add(_cred()),
                 lambda: credentials.delete(cid), credentials.recent):
        with pytest.raises(VaultLockedError):
            call()
    unlocked_vault.unlock(TEST_MASTER)
    assert credentials.get(cid).password == PWD


def test_no_secrets_in_logs(credentials, unlocked_vault, caplog):
    caplog.set_level(logging.DEBUG)
    cid = credentials.add(_cred())
    credentials.get(cid)
    credentials.search(SITE)
    unlocked_vault.lock()
    with pytest.raises(AuthenticationError):
        unlocked_vault.unlock("Wrong-Master-Pass-42!")
    unlocked_vault.unlock(TEST_MASTER)
    assert caplog.records
    for secret in (SITE, URL, USER, PWD, NOTE, TEST_MASTER, "Wrong-Master-Pass-42!"):
        assert secret not in caplog.text
    assert SITE not in repr(credentials.get(cid))


def test_change_master_password(credentials, unlocked_vault, db_path):
    cid = credentials.add(_cred())
    new = "New-Master-Pass-77!"
    with pytest.raises(AuthenticationError):
        unlocked_vault.change_master_password("Wrong-Master-Pass-42!", new, new)
    unlocked_vault.change_master_password(TEST_MASTER, new, new)
    assert credentials.get(cid).password == PWD
    unlocked_vault.lock()
    with pytest.raises(AuthenticationError):
        unlocked_vault.unlock(TEST_MASTER)
    unlocked_vault.unlock(new)
    assert credentials.get(cid).password == PWD
    assert new.encode() not in db_path.read_bytes()
