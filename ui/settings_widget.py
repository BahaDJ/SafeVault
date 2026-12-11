"""'Paramètres de sécurité' page: auto-lock, clipboard delay, master password change."""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFormLayout, QHBoxLayout, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget

from app.config import KDF_ALGORITHM, KDF_ITERATIONS, database_path
from services.settings_service import AUTO_LOCK_RANGE, CLIPBOARD_RANGE, SettingsService
from services.vault_service import AuthenticationError, VaultService
from ui.widgets import PasswordInput, StrengthMeter, card, label


class SettingsWidget(QWidget):
    settings_changed = Signal()

    def __init__(self, vault: VaultService, settings: SettingsService, notify: Callable[[str], None]) -> None:
        super().__init__()
        self._vault = vault
        self._settings = settings
        self._notify = notify

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        content = QWidget()
        content.setObjectName("root")
        scroll.setWidget(content)
        QVBoxLayout(self).addWidget(scroll)
        self.layout().setContentsMargins(0, 0, 0, 0)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(20)
        layout.addWidget(label("Paramètres de sécurité", "title"))

        # Locking & clipboard
        box = card()
        form = QFormLayout(box)
        form.setContentsMargins(24, 20, 24, 20)
        form.setSpacing(12)
        form.addRow(label("Verrouillage et presse-papiers", "h2"))
        self.auto_lock = QSpinBox()
        self.auto_lock.setRange(*AUTO_LOCK_RANGE)
        self.auto_lock.setSuffix(" min")
        self.clip = QSpinBox()
        self.clip.setRange(*CLIPBOARD_RANGE)
        self.clip.setSuffix(" s")
        form.addRow("Verrouillage auto. après inactivité", self.auto_lock)
        form.addRow("Vider le presse-papiers après", self.clip)
        save = QPushButton("Enregistrer")
        save.setObjectName("primary")
        save.clicked.connect(self._save_settings)
        form.addRow("", save)
        layout.addWidget(box)

        # Master password change
        box = card()
        form = QFormLayout(box)
        form.setContentsMargins(24, 20, 24, 20)
        form.setSpacing(12)
        form.addRow(label("Changer le mot de passe maître", "h2"))
        form.addRow(label("Toutes les entrées seront rechiffrées avec une nouvelle clé et un nouveau sel.", "muted"))
        self.current = PasswordInput("Mot de passe maître actuel")
        self.new = PasswordInput("Nouveau mot de passe maître")
        self.confirm = PasswordInput("Confirmez le nouveau mot de passe")
        self.strength = StrengthMeter()
        self.new.textChanged.connect(self.strength.update_for)
        self.pw_error = label("", "error")
        change = QPushButton("Changer le mot de passe maître")
        change.clicked.connect(self._change_master)
        form.addRow("Actuel", self.current)
        form.addRow("Nouveau", self.new)
        form.addRow("", self.strength)
        form.addRow("Confirmation", self.confirm)
        form.addRow("", self.pw_error)
        row = QHBoxLayout()
        row.addWidget(change)
        row.addStretch()
        form.addRow("", row)
        layout.addWidget(box)

        # Info
        box = card()
        info = QVBoxLayout(box)
        info.setContentsMargins(24, 20, 24, 20)
        info.addWidget(label("Informations sur le coffre", "h2"))
        details = label(
            f"Dérivation de clé : {KDF_ALGORITHM}, {KDF_ITERATIONS:_} itérations".replace("_", " ")
            + ", sel aléatoire de 16 octets\nChiffrement : Fernet (AES-128-CBC + HMAC-SHA256)\n"
            f"Emplacement : {database_path()}", "muted")
        details.setTextInteractionFlags(Qt.TextSelectableByMouse)
        info.addWidget(details)
        info.addWidget(label("Limite : la structure de la base SQLite et les dates de création restent "
                             "visibles ; seuls les champs sensibles sont chiffrés.", "muted"))
        layout.addWidget(box)
        layout.addStretch()

    def load(self) -> None:
        self.auto_lock.setValue(self._settings.auto_lock_minutes)
        self.clip.setValue(self._settings.clipboard_clear_seconds)

    def _save_settings(self) -> None:
        self._settings.auto_lock_minutes = self.auto_lock.value()
        self._settings.clipboard_clear_seconds = self.clip.value()
        self.settings_changed.emit()
        self._notify("Paramètres enregistrés.")

    def _change_master(self) -> None:
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self._vault.change_master_password(self.current.text(), self.new.text(), self.confirm.text())
        except (AuthenticationError, ValueError) as exc:
            self.pw_error.setText(str(exc))
            return
        finally:
            QGuiApplication.restoreOverrideCursor()
        self.clear_sensitive()
        self._notify("Mot de passe maître modifié.")

    def clear_sensitive(self) -> None:
        for field in (self.current, self.new, self.confirm):
            field.clear()
        self.pw_error.setText("")
