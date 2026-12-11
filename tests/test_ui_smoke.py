"""Headless GUI smoke tests (Qt offscreen platform)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from database.db_manager import DatabaseManager  # noqa: E402
from database.models import Credential  # noqa: E402
from services.credential_service import CredentialService  # noqa: E402
from services.settings_service import SettingsService  # noqa: E402
from services.vault_service import VaultService  # noqa: E402
from tests.conftest import TEST_MASTER  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402
from ui.passwords_widget import MASK, PasswordCell  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def _window(db):
    vault = VaultService(db)
    creds = CredentialService(db, vault)
    return MainWindow(vault, creds, SettingsService(db)), vault, creds


def test_first_launch_then_restart(qapp, db_path):
    db = DatabaseManager(db_path)
    window, vault, creds = _window(db)
    assert window.root.currentWidget() is window.setup
    window.setup.password.setText(TEST_MASTER)
    window.setup.confirmation.setText(TEST_MASTER)
    window.setup.submit.click()
    assert vault.is_unlocked and window.root.currentWidget() is window.shell
    creds.add(Credential(None, "SiteFictif", "", "user@exemple.test", "Fake-Pass-Xy9!"))
    window.close()
    db.close()

    db = DatabaseManager(db_path)
    window, vault, _ = _window(db)
    assert window.root.currentWidget() is window.login  # existing vault -> unlock screen
    window.login.password.setText("Wrong-Master-Pass-42!")
    window.login.submit.click()
    assert not vault.is_unlocked and "incorrect" in window.login.error.text()
    window.login.password.setText(TEST_MASTER)
    window.login.submit.click()
    assert vault.is_unlocked
    window.show_page(window.passwords)
    assert window.passwords.table.rowCount() == 1
    cell = window.passwords.table.cellWidget(0, 2)
    assert isinstance(cell, PasswordCell) and cell._text.text() == MASK  # hidden by default
    cell._btn.click()
    assert cell._text.text() == "Fake-Pass-Xy9!"
    assert window.dashboard.total.text() == "1"

    vault.lock()
    assert window.root.currentWidget() is window.login
    assert window.passwords.table.rowCount() == 0
    assert window.dashboard.total.text() == "0"
    window.close()
    db.close()


def test_clipboard_cleared_and_auto_lock(qapp, db_path):
    from PySide6.QtGui import QGuiApplication

    db = DatabaseManager(db_path)
    window, vault, _ = _window(db)
    vault.create_vault(TEST_MASTER, TEST_MASTER)
    window._on_unlocked()
    clipboard = QGuiApplication.clipboard()

    window.clipboard.copy("Fake-Clip-Secret-1")
    assert clipboard.text() == "Fake-Clip-Secret-1"
    window.clipboard.clear_if_ours()
    assert clipboard.text() == ""

    clipboard.setText("user text")  # not ours: must not be wiped
    window.clipboard.copy("Fake-Clip-Secret-2")
    clipboard.setText("user text")
    window.clipboard.clear_if_ours()
    assert clipboard.text() == "user text"

    assert window._idle_timer.isActive()
    window.generator.generate()
    window._auto_lock()  # what the inactivity timer fires
    assert not vault.is_unlocked
    assert window.root.currentWidget() is window.login
    assert window.generator.output.text() == ""
    assert "inactivité" in window.login.error.text()
    window.close()
    db.close()
