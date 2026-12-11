"""Top-level window: setup / unlock / application shell, navigation, auto-lock, notifications."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QDialog, QHBoxLayout, QLabel, QMainWindow, QPushButton, QStackedWidget,
    QVBoxLayout, QWidget,
)

from app.config import APP_TITLE, APP_VERSION
from services.credential_service import CredentialService
from services.settings_service import SettingsService
from services.vault_service import VaultService
from ui import styles
from ui.dashboard import DashboardWidget
from ui.generator_widget import GeneratorWidget
from ui.login_window import LoginWidget
from ui.passwords_widget import PasswordsWidget
from ui.settings_widget import SettingsWidget
from ui.setup_window import SetupWidget
from ui.widgets import SecureClipboard, label

_ACTIVITY_EVENTS = {QEvent.MouseButtonPress, QEvent.MouseMove, QEvent.KeyPress, QEvent.Wheel}


class Toast(QLabel):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setStyleSheet(
            f"background: {styles.SURFACE_2}; border: 1px solid {styles.ACCENT}; border-radius: 8px; padding: 10px 16px;"
        )
        self.hide()
        self._timer = QTimer(self, singleShot=True, interval=3000, timeout=self.hide)

    def show_message(self, text: str) -> None:
        self.setText(text)
        self.adjustSize()
        parent = self.parentWidget()
        self.move(parent.width() - self.width() - 24, parent.height() - self.height() - 24)
        self.raise_()
        self.show()
        self._timer.start()


class MainWindow(QMainWindow):
    def __init__(self, vault: VaultService, credentials: CredentialService, settings: SettingsService) -> None:
        super().__init__()
        self._vault = vault
        self._settings = settings
        self.setWindowTitle(APP_TITLE)
        self.resize(1100, 720)
        self.setMinimumSize(900, 600)

        self.clipboard = SecureClipboard(settings.clipboard_clear_seconds)
        self.toast = Toast(self)

        self.root = QStackedWidget()
        self.root.setObjectName("root")
        self.setCentralWidget(self.root)

        self.setup = SetupWidget(vault)
        self.login = LoginWidget(vault)
        self.dashboard = DashboardWidget(credentials)
        self.passwords = PasswordsWidget(credentials, self.clipboard, self.notify)
        self.generator = GeneratorWidget(self.clipboard, self.notify)
        self.settings_page = SettingsWidget(vault, settings, self.notify)
        self.shell = self._build_shell()
        for widget in (self.setup, self.login, self.shell):
            self.root.addWidget(widget)

        self.setup.vault_created.connect(self._on_unlocked)
        self.login.unlocked.connect(self._on_unlocked)
        self.dashboard.search_requested.connect(self._open_search)
        self.dashboard.add_requested.connect(self.passwords.add_credential)
        self.passwords.data_changed.connect(self.dashboard.refresh)
        self.settings_page.settings_changed.connect(self._apply_settings)
        vault.add_lock_listener(self._on_locked)

        self._idle_timer = QTimer(self, singleShot=True, timeout=self._auto_lock)
        QApplication.instance().installEventFilter(self)

        if vault.is_initialized():
            self.root.setCurrentWidget(self.login)
            self.login.reset()
        else:
            self.root.setCurrentWidget(self.setup)

    # --- layout --------------------------------------------------------------
    def _build_shell(self) -> QWidget:
        shell = QWidget()
        row = QHBoxLayout(shell)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(230)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(14, 22, 14, 18)
        side.setSpacing(4)
        logo = QHBoxLayout()
        shield = QLabel(styles.ICON["shield"])
        shield.setObjectName("icon")
        shield.setStyleSheet(f"font-size: 18pt; color: {styles.ACCENT};")
        logo.addWidget(shield)
        logo.addWidget(label("SafeVault", "logo"))
        logo.addStretch()
        side.addLayout(logo)
        side.addSpacing(20)

        self.pages = QStackedWidget()
        self.nav_group = QButtonGroup(self)
        for glyph, text, page in (
            ("home", "Tableau de bord", self.dashboard),
            ("list", "Mes mots de passe", self.passwords),
            ("generator", "Générateur", self.generator),
            ("settings", "Paramètres", self.settings_page),
        ):
            self.pages.addWidget(page)
            btn = QPushButton(f"  {text}")
            btn.setObjectName("nav")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, p=page: self.show_page(p))
            self.nav_group.addButton(btn)
            btn.setProperty("page", page)
            side.addWidget(btn)
        side.addStretch()
        lock = QPushButton("Verrouiller")
        lock.setObjectName("danger")
        lock.setCursor(Qt.PointingHandCursor)
        lock.setToolTip("Verrouiller le coffre (Ctrl+L)")
        lock.setShortcut("Ctrl+L")
        lock.clicked.connect(self._vault.lock)
        side.addWidget(lock)
        side.addWidget(label(f"Version {APP_VERSION}", "muted"))

        row.addWidget(sidebar)
        row.addWidget(self.pages, 1)
        return shell

    def show_page(self, page: QWidget) -> None:
        for btn in self.nav_group.buttons():
            btn.setChecked(btn.property("page") is page)
        if page is self.dashboard:
            self.dashboard.refresh()
        elif page is self.passwords:
            self.passwords.refresh()
        elif page is self.settings_page:
            self.settings_page.load()
        self.pages.setCurrentWidget(page)

    def _open_search(self, query: str) -> None:
        self.passwords.search.setText(query)
        self.show_page(self.passwords)

    def notify(self, text: str) -> None:
        self.toast.show_message(text)

    # --- lock lifecycle ------------------------------------------------------
    def _apply_settings(self) -> None:
        self.clipboard.delay_seconds = self._settings.clipboard_clear_seconds
        self._restart_idle_timer()

    def _restart_idle_timer(self) -> None:
        if self._vault.is_unlocked:
            self._idle_timer.start(self._settings.auto_lock_minutes * 60_000)

    def _on_unlocked(self) -> None:
        self._apply_settings()
        self.root.setCurrentWidget(self.shell)
        self.show_page(self.dashboard)

    def _auto_lock(self) -> None:
        if self._vault.is_unlocked:
            self._vault.lock()
            self.login.error.setText("Coffre verrouillé automatiquement après inactivité.")

    def _on_locked(self) -> None:
        """Hide and drop all decrypted data from the UI."""
        self._idle_timer.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                widget.reject()  # dialogs may hold decrypted values
        self.clipboard.clear_if_ours()
        for page in (self.dashboard, self.passwords, self.generator, self.settings_page):
            page.clear_sensitive()
        self.root.setCurrentWidget(self.login)
        self.login.reset()

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if event.type() in _ACTIVITY_EVENTS and self._vault.is_unlocked:
            self._restart_idle_timer()
        return super().eventFilter(obj, event)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._vault.lock()
        super().closeEvent(event)
