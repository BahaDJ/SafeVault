"""'Mes mots de passe' page: searchable list with reveal/copy/edit/delete actions."""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QStackedWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from database.models import Credential
from security.encryption import DecryptionError
from services.credential_service import CredentialNotFoundError, CredentialService
from services.vault_service import VaultLockedError
from ui.password_dialog import PasswordDialog
from ui.widgets import SecureClipboard, confirm, icon_button, label, show_error, site_avatar

MASK = "•" * 10  # fixed length: does not reveal the real password length

Notify = Callable[[str], None]


class PasswordCell(QWidget):
    """Masked password with an explicit reveal toggle; decrypts only on demand."""

    def __init__(self, fetch: Callable[[], str | None]) -> None:
        super().__init__()
        self._fetch = fetch
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 0, 4, 0)
        self._text = QLabel(MASK)
        self._text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._btn = icon_button("show", "Afficher le mot de passe")
        self._btn.clicked.connect(self._toggle)
        layout.addWidget(self._text, 1)
        layout.addWidget(self._btn)

    def _toggle(self) -> None:
        if self._text.text() == MASK:
            password = self._fetch()
            if password is None:
                return
            self._text.setText(password)
            self._text.setStyleSheet("font-family: Consolas;")
            self._btn.setText("")
            self._btn.setToolTip("Masquer le mot de passe")
        else:
            self._text.setText(MASK)
            self._text.setStyleSheet("")
            self._btn.setText("")
            self._btn.setToolTip("Afficher le mot de passe")


class PasswordsWidget(QWidget):
    data_changed = Signal()

    def __init__(self, credentials: CredentialService, clipboard: SecureClipboard, notify: Notify) -> None:
        super().__init__()
        self._credentials = credentials
        self._clipboard = clipboard
        self._notify = notify

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(16)

        header = QHBoxLayout()
        header.addWidget(label("Mes mots de passe", "title"))
        header.addStretch()
        add = QPushButton("+  Ajouter un compte")
        add.setObjectName("primary")
        add.setCursor(Qt.PointingHandCursor)
        add.clicked.connect(self.add_credential)
        header.addWidget(add)
        layout.addLayout(header)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Rechercher par site, URL ou identifiant…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        layout.addWidget(self.search)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Site", "Identifiant", "Mot de passe", "Actions"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setIconSize(self.table.iconSize().expandedTo(site_avatar("a").size()))
        self.table.verticalHeader().setDefaultSectionSize(52)
        head = self.table.horizontalHeader()
        head.setSectionResizeMode(0, QHeaderView.Stretch)
        head.setSectionResizeMode(1, QHeaderView.Stretch)
        head.setSectionResizeMode(2, QHeaderView.Stretch)
        head.setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.setColumnWidth(3, 170)
        self.table.cellDoubleClicked.connect(lambda row, _c: self.edit_credential(self._row_id(row)))

        self.empty = label("", "muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.table)
        self.stack.addWidget(self.empty)
        layout.addWidget(self.stack, 1)

    # --- data ----------------------------------------------------------------
    def _row_id(self, row: int) -> int:
        return int(self.table.item(row, 0).data(Qt.UserRole))

    def refresh(self) -> None:
        self.table.setRowCount(0)
        try:
            items = self._credentials.search(self.search.text())
        except VaultLockedError:
            return
        except DecryptionError as exc:
            show_error(self, str(exc))
            return
        if not items:
            self.empty.setText(
                "Aucun résultat pour cette recherche." if self.search.text().strip()
                else "Votre coffre est vide.\nCliquez sur « Ajouter un compte » pour enregistrer votre premier identifiant."
            )
            self.stack.setCurrentWidget(self.empty)
            return
        self.stack.setCurrentWidget(self.table)
        for cred in items:
            self._append_row(cred)

    def _append_row(self, cred: Credential) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        site = QTableWidgetItem(QIcon(site_avatar(cred.website_name)), "  " + cred.website_name)
        site.setData(Qt.UserRole, cred.id)
        site.setToolTip(cred.url or cred.website_name)
        self.table.setItem(row, 0, site)
        self.table.setItem(row, 1, QTableWidgetItem(cred.username))
        cid = cred.id
        self.table.setCellWidget(row, 2, PasswordCell(lambda: self._fetch_password(cid)))

        actions = QWidget()
        box = QHBoxLayout(actions)
        box.setContentsMargins(4, 0, 4, 0)
        box.setSpacing(2)
        for glyph, tip, handler, danger in (
            ("user", "Copier l'identifiant", lambda: self._copy(cid, "username"), False),
            ("copy", "Copier le mot de passe", lambda: self._copy(cid, "password"), False),
            ("edit", "Voir / modifier", lambda: self.edit_credential(cid), False),
            ("delete", "Supprimer", lambda: self.delete_credential(cid), True),
        ):
            btn = icon_button(glyph, tip, danger)
            btn.clicked.connect(handler)
            box.addWidget(btn)
        self.table.setCellWidget(row, 3, actions)

    def clear_sensitive(self) -> None:
        self.table.setRowCount(0)
        self.search.clear()

    # --- actions -------------------------------------------------------------
    def _get(self, credential_id: int) -> Credential | None:
        try:
            return self._credentials.get(credential_id)
        except VaultLockedError:
            return None
        except (CredentialNotFoundError, DecryptionError) as exc:
            show_error(self, str(exc))
            self.refresh()
            return None

    def _fetch_password(self, credential_id: int) -> str | None:
        cred = self._get(credential_id)
        return cred.password if cred else None

    def _copy(self, credential_id: int, field: str) -> None:
        cred = self._get(credential_id)
        if cred is None:
            return
        if field == "password":
            self._clipboard.copy(cred.password)
            self._notify(f"Mot de passe copié. Le presse-papiers sera vidé dans {self._clipboard.delay_seconds} s.")
        else:
            self._clipboard.copy(cred.username, sensitive=False)
            self._notify("Identifiant copié.")

    def add_credential(self) -> None:
        dialog = PasswordDialog(self, self._clipboard)
        if dialog.exec() and dialog.result_credential:
            self._save(lambda: self._credentials.add(dialog.result_credential), "Compte ajouté.")

    def edit_credential(self, credential_id: int) -> None:
        cred = self._get(credential_id)
        if cred is None:
            return
        dialog = PasswordDialog(self, self._clipboard, cred)
        if dialog.exec() and dialog.result_credential:
            self._save(lambda: self._credentials.update(dialog.result_credential), "Compte mis à jour.")

    def delete_credential(self, credential_id: int) -> None:
        cred = self._get(credential_id)
        if cred is None:
            return
        if confirm(self, "Supprimer le compte",
                   f"Supprimer définitivement « {cred.website_name} » ?\nCette action est irréversible."):
            self._save(lambda: self._credentials.delete(credential_id), "Compte supprimé.")

    def _save(self, operation: Callable[[], object], success: str) -> None:
        try:
            operation()
        except (ValueError, CredentialNotFoundError) as exc:
            show_error(self, str(exc))
        else:
            self._notify(success)
        self.refresh()
        self.data_changed.emit()
