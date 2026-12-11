import pytest

from database.db_manager import DatabaseManager, VaultAlreadyInitializedError
from services.vault_service import AuthenticationError, VaultLockedError, VaultService
from tests.conftest import TEST_MASTER


def test_initialization(vault):
    assert not vault.is_initialized()
    vault.create_vault(TEST_MASTER, TEST_MASTER)
    assert vault.is_initialized() and vault.is_unlocked


@pytest.mark.parametrize("pw,confirm", [("short", "short"), (TEST_MASTER, TEST_MASTER + "x")])
def test_invalid_master_password_rejected_on_creation(vault, pw, confirm):
    with pytest.raises(ValueError):
        vault.create_vault(pw, confirm)
    assert not vault.is_initialized()


def test_no_reinitialization(unlocked_vault):
    with pytest.raises(VaultAlreadyInitializedError):
        unlocked_vault.create_vault("Another-Master-99!", "Another-Master-99!")


def test_correct_password_unlocks(unlocked_vault):
    unlocked_vault.lock()
    assert not unlocked_vault.is_unlocked
    unlocked_vault.unlock(TEST_MASTER)
    assert unlocked_vault.is_unlocked


@pytest.mark.parametrize("wrong", ["Wrong-Master-Pass-42!", "", TEST_MASTER.lower()])
def test_wrong_password_rejected(unlocked_vault, wrong):
    unlocked_vault.lock()
    with pytest.raises(AuthenticationError):
        unlocked_vault.unlock(wrong)
    assert not unlocked_vault.is_unlocked


def test_retry_delay_grows(unlocked_vault):
    unlocked_vault.lock()
    for _ in range(4):
        with pytest.raises(AuthenticationError):
            unlocked_vault.unlock("Wrong-Master-Pass-42!")
    assert unlocked_vault.retry_delay_seconds() == 4
    unlocked_vault.unlock(TEST_MASTER)
    assert unlocked_vault.retry_delay_seconds() == 0


def test_master_password_never_persisted(unlocked_vault, db_path):
    raw = db_path.read_bytes()
    assert TEST_MASTER.encode() not in raw
    assert TEST_MASTER.encode("utf-16-le") not in raw


def test_key_not_on_disk(unlocked_vault, db, db_path):
    import base64

    from security.key_derivation import derive_key

    config = db.get_vault_config()
    b64_key = derive_key(TEST_MASTER, config.salt, config.kdf_iterations)
    raw = db_path.read_bytes()
    assert b64_key not in raw
    assert base64.urlsafe_b64decode(b64_key) not in raw


def test_lock_blocks_cipher_and_notifies(unlocked_vault):
    calls = []
    unlocked_vault.add_lock_listener(lambda: calls.append(1))
    unlocked_vault.lock()
    with pytest.raises(VaultLockedError):
        _ = unlocked_vault.cipher
    assert calls == [1]


def test_restart_with_existing_vault(db_path):
    db = DatabaseManager(db_path)
    VaultService(db).create_vault(TEST_MASTER, TEST_MASTER)
    db.close()
    db2 = DatabaseManager(db_path)
    service = VaultService(db2)
    assert service.is_initialized() and not service.is_unlocked
    service.unlock(TEST_MASTER)
    assert service.is_unlocked
    db2.close()
