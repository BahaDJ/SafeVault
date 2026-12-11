import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Fake test-only master password; never a real one.
TEST_MASTER = "Test-Master-Pass-42!"


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "test_vault.db"


@pytest.fixture
def db(db_path):
    from database.db_manager import DatabaseManager

    manager = DatabaseManager(db_path)
    yield manager
    manager.close()


@pytest.fixture
def vault(db):
    from services.vault_service import VaultService

    return VaultService(db)


@pytest.fixture
def unlocked_vault(vault):
    vault.create_vault(TEST_MASTER, TEST_MASTER)
    return vault


@pytest.fixture
def credentials(unlocked_vault, db):
    from services.credential_service import CredentialService

    return CredentialService(db, unlocked_vault)
