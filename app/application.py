"""Composition root: wires database, services and UI together."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from app.config import APP_NAME, database_path, setup_logging
from database.db_manager import DatabaseManager
from services.credential_service import CredentialService
from services.settings_service import SettingsService
from services.vault_service import VaultService
from ui.main_window import MainWindow
from ui.styles import STYLESHEET

logger = logging.getLogger(__name__)


def _log_uncaught(exc_type, exc, tb) -> None:
    # Our exception messages never contain secrets; Credential.__repr__ hides values.
    logger.critical("Unhandled exception", exc_info=(exc_type, exc, tb))


def run(db_path: Path | None = None) -> int:
    setup_logging()
    sys.excepthook = _log_uncaught
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)

    db = DatabaseManager(db_path or database_path())
    vault = VaultService(db)
    window = MainWindow(vault, CredentialService(db, vault), SettingsService(db))
    app.aboutToQuit.connect(vault.lock)
    window.show()
    logger.info("Application started.")
    try:
        return app.exec()
    finally:
        vault.lock()
        db.close()
