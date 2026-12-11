"""Unlock screen. Shows no vault content before successful authentication."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from services.vault_service import AuthenticationError, VaultService
from ui import styles
from ui.widgets import PasswordInput, card, label


class LoginWidget(QWidget):
    unlocked = Signal()

    def __init__(self, vault: VaultService) -> None:
        super().__init__()
        self._vault = vault
        self._wait_left = 0
        self._countdown = QTimer(self)
        self._countdown.setInterval(1000)
        self._countdown.timeout.connect(self._tick)

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignCenter)
        box = card()
        box.setFixedWidth(420)
        outer.addWidget(box)

        layout = QVBoxLayout(box)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(12)
        shield = QLabel(styles.ICON["shield"])
        shield.setObjectName("icon")
        shield.setStyleSheet(f"font-size: 34pt; color: {styles.ACCENT};")
        shield.setAlignment(Qt.AlignCenter)
        layout.addWidget(shield)
        title = label("Coffre verrouillé", "title")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        hint = label("Saisissez votre mot de passe maître pour déverrouiller SafeVault.", "muted")
        hint.setAlignment(Qt.AlignCenter)
        layout.addWidget(hint)

        self.password = PasswordInput("Mot de passe maître")
        self.error = label("", "error")
        self.submit = QPushButton("Déverrouiller")
        self.submit.setObjectName("primary")
        self.submit.setCursor(Qt.PointingHandCursor)
        layout.addWidget(self.password)
        layout.addWidget(self.error)
        layout.addWidget(self.submit)

        self.password.returnPressed.connect(self._unlock)
        self.submit.clicked.connect(self._unlock)

    def reset(self) -> None:
        self.password.clear()
        if not self._countdown.isActive():
            self.error.setText("")
        self.password.setFocus()

    def _unlock(self) -> None:
        if self._wait_left > 0 or not self.password.text():
            return
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self._vault.unlock(self.password.text())
        except AuthenticationError as exc:
            self.error.setText(str(exc))
            self.password.selectAll()
            self._start_backoff()
            return
        finally:
            QGuiApplication.restoreOverrideCursor()
        self.password.clear()
        self.error.setText("")
        self.unlocked.emit()

    def _start_backoff(self) -> None:
        self._wait_left = self._vault.retry_delay_seconds()
        if self._wait_left:
            self.submit.setEnabled(False)
            self.password.setEnabled(False)
            self._tick_text()
            self._countdown.start()

    def _tick(self) -> None:
        self._wait_left -= 1
        if self._wait_left <= 0:
            self._countdown.stop()
            self.submit.setEnabled(True)
            self.password.setEnabled(True)
            self.error.setText("Mot de passe maître incorrect. Vous pouvez réessayer.")
            self.password.setFocus()
        else:
            self._tick_text()

    def _tick_text(self) -> None:
        self.error.setText(f"Trop de tentatives échouées. Réessayez dans {self._wait_left} s.")
