"""First-launch screen: create the master password and the encrypted vault."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from app.config import MASTER_PASSWORD_MIN_LENGTH
from services.vault_service import VaultService, validate_new_master_password
from ui.widgets import PasswordInput, StrengthMeter, card, label


class SetupWidget(QWidget):
    vault_created = Signal()

    def __init__(self, vault: VaultService) -> None:
        super().__init__()
        self._vault = vault
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignCenter)
        box = card()
        box.setFixedWidth(460)
        outer.addWidget(box)

        layout = QVBoxLayout(box)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(12)
        layout.addWidget(label("Bienvenue dans SafeVault", "title"))
        layout.addWidget(label(
            "Créez votre mot de passe maître. Il est le seul moyen d'ouvrir votre coffre : "
            "il n'est stocké nulle part et ne peut pas être récupéré en cas d'oubli.", "muted"))

        self.password = PasswordInput(f"Mot de passe maître (min. {MASTER_PASSWORD_MIN_LENGTH} caractères)")
        self.confirmation = PasswordInput("Confirmez le mot de passe maître")
        self.strength = StrengthMeter()
        self.error = label("", "error")
        self.submit = QPushButton("Créer mon coffre")
        self.submit.setObjectName("primary")
        self.submit.setCursor(Qt.PointingHandCursor)

        layout.addWidget(label("Mot de passe maître"))
        layout.addWidget(self.password)
        layout.addWidget(self.strength)
        layout.addWidget(label("Confirmation"))
        layout.addWidget(self.confirmation)
        layout.addWidget(self.error)
        layout.addWidget(self.submit)

        self.password.textChanged.connect(self._on_change)
        self.confirmation.textChanged.connect(self._on_change)
        self.confirmation.returnPressed.connect(self._create)
        self.submit.clicked.connect(self._create)
        self._on_change()

    def _on_change(self) -> None:
        self.strength.update_for(self.password.text())
        self.error.setText("")
        self.submit.setEnabled(bool(self.password.text() and self.confirmation.text()))

    def _create(self) -> None:
        pw, confirmation = self.password.text(), self.confirmation.text()
        errors = validate_new_master_password(pw, confirmation)
        if errors:
            self.error.setText("\n".join(errors))
            return
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self._vault.create_vault(pw, confirmation)
        except Exception as exc:  # noqa: BLE001 - shown to the user, no secret in message
            self.error.setText(str(exc))
            return
        finally:
            QGuiApplication.restoreOverrideCursor()
        self.password.clear()
        self.confirmation.clear()
        self.vault_created.emit()
