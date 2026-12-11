"""Reusable UI building blocks."""
from __future__ import annotations

import hashlib

from PySide6.QtCore import QMimeData, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QProgressBar, QToolButton, QVBoxLayout, QWidget,
)

from services.password_strength import evaluate_password
from ui import styles

# Windows clipboard formats that ask Win+V history / cloud clipboard to skip the content.
_EXCLUDE_FORMATS = (
    'application/x-qt-windows-mime;value="ExcludeClipboardContentFromMonitorProcessing"',
    'application/x-qt-windows-mime;value="CanIncludeInClipboardHistory"',
    'application/x-qt-windows-mime;value="CanUploadToCloudClipboard"',
)


class SecureClipboard:
    """Copies text and clears it after a delay if it is still ours (best effort)."""

    def __init__(self, delay_seconds: int) -> None:
        self.delay_seconds = delay_seconds
        self._last: str | None = None
        self._generation = 0

    def copy(self, text: str, sensitive: bool = True) -> None:
        mime = QMimeData()
        mime.setText(text)
        if sensitive:
            for fmt in _EXCLUDE_FORMATS:
                mime.setData(fmt, b"\x00\x00\x00\x00")  # DWORD 0 = not allowed
        QGuiApplication.clipboard().setMimeData(mime)
        if sensitive:
            self._last = text
            self._generation += 1
            generation = self._generation  # an older timer must not clear a newer copy early
            QTimer.singleShot(self.delay_seconds * 1000,
                              lambda: generation == self._generation and self.clear_if_ours())

    def clear_if_ours(self) -> None:
        clipboard = QGuiApplication.clipboard()
        if self._last is not None and clipboard.text() == self._last:
            clipboard.clear()
        self._last = None


def icon_button(glyph: str, tooltip: str, danger: bool = False) -> QToolButton:
    btn = QToolButton()
    btn.setText(styles.ICON[glyph])
    btn.setToolTip(tooltip)
    btn.setAccessibleName(tooltip)
    btn.setCursor(Qt.PointingHandCursor)
    if danger:
        btn.setObjectName("dangerIcon")
    return btn


def card() -> QFrame:
    frame = QFrame()
    frame.setObjectName("card")
    return frame


def label(text: str, object_name: str = "") -> QLabel:
    lbl = QLabel(text)
    if object_name:
        lbl.setObjectName(object_name)
    lbl.setWordWrap(object_name in ("muted", "error"))
    return lbl


def site_avatar(name: str, size: int = 32) -> QPixmap:
    """Offline fallback icon: first letter on a color derived from the name (no network)."""
    palette = ["#2fbf8f", "#4c8dff", "#a774ff", "#f2b33d", "#ef5b5b", "#2bb3c0", "#f0803c"]
    color = palette[int(hashlib.sha256(name.casefold().encode()).hexdigest(), 16) % len(palette)]
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor(color))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(0, 0, size, size, size * 0.28, size * 0.28)
    painter.setPen(QColor(styles.BG))
    font = QFont("Segoe UI", int(size * 0.42), QFont.Bold)
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignCenter, (name.strip()[:1] or "?").upper())
    painter.end()
    return pix


class PasswordInput(QLineEdit):
    """Password field with a show/hide toggle."""

    def __init__(self, placeholder: str = "") -> None:
        super().__init__()
        self.setEchoMode(QLineEdit.Password)
        self.setPlaceholderText(placeholder)
        self._toggle = self.addAction(self._glyph_icon("show"), QLineEdit.TrailingPosition)
        self._toggle.setToolTip("Afficher le mot de passe")
        self._toggle.triggered.connect(self.toggle_visibility)

    @staticmethod
    def _glyph_icon(glyph: str):
        from PySide6.QtGui import QIcon

        pix = QPixmap(20, 20)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setPen(QColor(styles.MUTED))
        font = QFont()
        font.setFamilies(["Segoe Fluent Icons", "Segoe MDL2 Assets"])
        font.setPointSize(11)
        painter.setFont(font)
        painter.drawText(pix.rect(), Qt.AlignCenter, styles.ICON[glyph])
        painter.end()
        return QIcon(pix)

    def toggle_visibility(self) -> None:
        hidden = self.echoMode() == QLineEdit.Password
        self.setEchoMode(QLineEdit.Normal if hidden else QLineEdit.Password)
        self._toggle.setIcon(self._glyph_icon("hide" if hidden else "show"))
        self._toggle.setToolTip("Masquer le mot de passe" if hidden else "Afficher le mot de passe")


class StrengthMeter(QWidget):
    """Bar + label + French feedback for a password field."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        row = QHBoxLayout()
        self._bar = QProgressBar()
        self._bar.setRange(0, 4)
        self._bar.setTextVisible(False)
        self._label = QLabel()
        self._label.setFixedWidth(80)
        row.addWidget(self._bar, 1)
        row.addWidget(self._label)
        layout.addLayout(row)
        self._feedback = label("", "muted")
        layout.addWidget(self._feedback)
        self.update_for("")

    def update_for(self, password: str) -> None:
        result = evaluate_password(password)
        color = styles.STRENGTH_COLORS[result.score]
        self._bar.setValue(max(result.score, 1) if password else 0)  # keep red visible at score 0
        self._bar.setStyleSheet(f"QProgressBar::chunk {{ background: {color}; border-radius: 3px; }}")
        self._label.setText(result.label if password else "")
        self._label.setStyleSheet(f"color: {color};")
        self._feedback.setText(" ".join(result.feedback) if password else "Estimation indicative de la robustesse.")


def confirm(parent: QWidget, title: str, text: str, ok_text: str = "Supprimer") -> bool:
    box = QMessageBox(QMessageBox.Warning, title, text, parent=parent)
    ok = box.addButton(ok_text, QMessageBox.AcceptRole)
    box.addButton("Annuler", QMessageBox.RejectRole)
    box.exec()
    return box.clickedButton() is ok


def show_error(parent: QWidget, text: str) -> None:
    QMessageBox.critical(parent, "Erreur", text)
