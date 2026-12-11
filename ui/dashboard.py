"""'Tableau de bord' page: totals, weak-password count, recent accounts, quick search."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from security.encryption import DecryptionError
from services.credential_service import CredentialService
from services.password_strength import evaluate_password
from services.vault_service import VaultLockedError
from ui.widgets import card, label, show_error, site_avatar


class DashboardWidget(QWidget):
    search_requested = Signal(str)
    add_requested = Signal()

    def __init__(self, credentials: CredentialService) -> None:
        super().__init__()
        self._credentials = credentials
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(20)

        header = QHBoxLayout()
        header.addWidget(label("Tableau de bord", "title"))
        header.addStretch()
        add = QPushButton("+  Ajouter un compte")
        add.setObjectName("primary")
        add.setCursor(Qt.PointingHandCursor)
        add.clicked.connect(self.add_requested)
        header.addWidget(add)
        layout.addLayout(header)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Rechercher un compte puis appuyez sur Entrée…")
        self.search.returnPressed.connect(self._search)
        layout.addWidget(self.search)

        stats = QHBoxLayout()
        stats.setSpacing(16)
        self.total = self._stat_card(stats, "Comptes enregistrés")
        self.weak = self._stat_card(stats, "Mots de passe faibles")
        layout.addLayout(stats)

        recent_card = card()
        recent_layout = QVBoxLayout(recent_card)
        recent_layout.setContentsMargins(20, 18, 20, 18)
        recent_layout.addWidget(label("Ajoutés récemment", "h2"))
        self.recent_grid = QGridLayout()
        self.recent_grid.setHorizontalSpacing(12)
        self.recent_grid.setVerticalSpacing(10)
        recent_layout.addLayout(self.recent_grid)
        recent_layout.addStretch()
        layout.addWidget(recent_card, 1)

    @staticmethod
    def _stat_card(parent: QHBoxLayout, title: str) -> QLabel:
        box = card()
        inner = QVBoxLayout(box)
        inner.setContentsMargins(20, 18, 20, 18)
        value = label("0", "stat")
        inner.addWidget(value)
        inner.addWidget(label(title, "muted"))
        parent.addWidget(box)
        return value

    def _search(self) -> None:
        self.search_requested.emit(self.search.text())
        self.search.clear()

    def clear_sensitive(self) -> None:
        self.total.setText("0")
        self.weak.setText("0")
        self.search.clear()
        while self.recent_grid.count():
            widget = self.recent_grid.takeAt(0).widget()
            widget.setParent(None)  # detach now; deleteLater alone leaves it visible until the loop runs
            widget.deleteLater()

    def refresh(self) -> None:
        self.clear_sensitive()
        try:
            all_items = self._credentials.list_all()
            recent = self._credentials.recent(5)
        except VaultLockedError:
            return
        except DecryptionError as exc:
            show_error(self, str(exc))
            return
        self.total.setText(str(len(all_items)))
        self.weak.setText(str(sum(evaluate_password(c.password).score <= 1 for c in all_items)))
        if not recent:
            self.recent_grid.addWidget(label("Aucun compte pour le moment. Ajoutez votre premier identifiant.", "muted"), 0, 0)
            return
        for row, cred in enumerate(recent):
            icon = QLabel()
            icon.setPixmap(site_avatar(cred.website_name, 36))
            self.recent_grid.addWidget(icon, row, 0)
            self.recent_grid.addWidget(label(cred.website_name), row, 1)
            self.recent_grid.addWidget(label(cred.username, "muted"), row, 2)
            self.recent_grid.addWidget(label(cred.created_at[:10], "muted"), row, 3)
        self.recent_grid.setColumnStretch(1, 1)
        self.recent_grid.setColumnStretch(2, 1)
