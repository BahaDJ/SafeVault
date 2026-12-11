"""Add / view-and-edit credential dialog."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QFormLayout, QHBoxLayout, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from database.models import Credential
from security.password_generator import generate_password
from services.credential_service import validate_credential
from ui.widgets import PasswordInput, StrengthMeter, SecureClipboard, icon_button, label


class PasswordDialog(QDialog):
    def __init__(self, parent: QWidget, clipboard: SecureClipboard, credential: Credential | None = None) -> None:
        super().__init__(parent)
        self._clipboard = clipboard
        self._id = credential.id if credential else None
        self.result_credential: Credential | None = None
        self.setWindowTitle("Modifier le compte" if credential else "Ajouter un compte")
        self.setMinimumWidth(520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)
        layout.addWidget(label(self.windowTitle(), "h2"))
        if credential:
            layout.addWidget(label(f"Créé le {credential.created_at[:10]} · modifié le {credential.updated_at[:10]}", "muted"))

        self.website = QLineEdit()
        self.website.setPlaceholderText("Ex. : Messagerie")
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://exemple.com (facultatif)")
        self.username = QLineEdit()
        self.username.setPlaceholderText("Identifiant ou adresse e-mail")
        self.password = PasswordInput("Mot de passe")
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText("Notes (facultatif)")
        self.notes.setFixedHeight(80)
        self.strength = StrengthMeter()

        user_row = QHBoxLayout()
        user_row.addWidget(self.username, 1)
        copy_user = icon_button("copy", "Copier l'identifiant")
        copy_user.clicked.connect(lambda: self._clipboard.copy(self.username.text(), sensitive=False))
        user_row.addWidget(copy_user)

        pw_row = QHBoxLayout()
        pw_row.addWidget(self.password, 1)
        copy_pw = icon_button("copy", "Copier le mot de passe")
        copy_pw.clicked.connect(lambda: self._clipboard.copy(self.password.text()))
        gen = icon_button("generator", "Générer un mot de passe sécurisé")
        gen.clicked.connect(self._generate)
        pw_row.addWidget(copy_pw)
        pw_row.addWidget(gen)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignLeft)
        form.addRow("Nom du site *", self.website)
        form.addRow("URL", self.url)
        form.addRow("Identifiant *", user_row)
        form.addRow("Mot de passe *", pw_row)
        form.addRow("", self.strength)
        form.addRow("Notes", self.notes)
        layout.addLayout(form)

        self.error = label("", "error")
        layout.addWidget(self.error)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("Annuler")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Enregistrer")
        save.setObjectName("primary")
        save.setDefault(True)
        save.clicked.connect(self._save)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

        self.password.textChanged.connect(self.strength.update_for)
        if credential:
            self.website.setText(credential.website_name)
            self.url.setText(credential.url)
            self.username.setText(credential.username)
            self.password.setText(credential.password)
            self.notes.setPlainText(credential.notes)

    def _generate(self) -> None:
        self.password.setText(generate_password(20))
        if self.password.echoMode() == QLineEdit.Password:
            self.password.toggle_visibility()

    def credential(self) -> Credential:
        return Credential(
            id=self._id,
            website_name=self.website.text(),
            url=self.url.text(),
            username=self.username.text(),
            password=self.password.text(),
            notes=self.notes.toPlainText(),
        )

    def _save(self) -> None:
        cred = self.credential()
        errors = validate_credential(cred)
        if errors:
            self.error.setText("\n".join(errors))
            return
        self.result_credential = cred
        self.accept()

    def done(self, result: int) -> None:
        # Drop plaintext from widgets as soon as the dialog closes.
        super().done(result)
        for field in (self.website, self.url, self.username, self.password):
            field.clear()
        self.notes.clear()
