"""'Générateur' page: secure password generator."""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QHBoxLayout, QLineEdit, QPushButton, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

from security.password_generator import MAX_LENGTH, MIN_LENGTH, generate_password
from ui.widgets import SecureClipboard, StrengthMeter, card, label


class GeneratorWidget(QWidget):
    def __init__(self, clipboard: SecureClipboard, notify: Callable[[str], None]) -> None:
        super().__init__()
        self._clipboard = clipboard
        self._notify = notify
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(20)
        layout.addWidget(label("Générateur de mots de passe", "title"))
        layout.addWidget(label("Les mots de passe sont générés localement avec le module « secrets » "
                               "(générateur aléatoire cryptographique du système).", "muted"))

        box = card()
        inner = QVBoxLayout(box)
        inner.setContentsMargins(24, 24, 24, 24)
        inner.setSpacing(14)

        out_row = QHBoxLayout()
        self.output = QLineEdit()
        self.output.setObjectName("bigOutput")
        self.output.setReadOnly(True)
        regen = QPushButton("Régénérer")
        regen.clicked.connect(self.generate)
        copy = QPushButton("Copier")
        copy.setObjectName("primary")
        copy.clicked.connect(self._copy)
        out_row.addWidget(self.output, 1)
        out_row.addWidget(regen)
        out_row.addWidget(copy)
        inner.addLayout(out_row)
        self.strength = StrengthMeter()
        inner.addWidget(self.strength)

        len_row = QHBoxLayout()
        len_row.addWidget(label("Longueur"))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(MIN_LENGTH, 64)
        self.spin = QSpinBox()
        self.spin.setRange(MIN_LENGTH, MAX_LENGTH)
        self.slider.valueChanged.connect(self.spin.setValue)
        self.spin.valueChanged.connect(lambda v: self.slider.setValue(min(v, 64)))
        self.spin.valueChanged.connect(self.generate)
        len_row.addWidget(self.slider, 1)
        len_row.addWidget(self.spin)
        inner.addLayout(len_row)

        self.upper = QCheckBox("Majuscules (A-Z)")
        self.lower = QCheckBox("Minuscules (a-z)")
        self.digits = QCheckBox("Chiffres (0-9)")
        self.symbols = QCheckBox("Caractères spéciaux (!@#…)")
        self.ambiguous = QCheckBox("Exclure les caractères ambigus (l, 1, O, 0…)")
        for cb in (self.upper, self.lower, self.digits, self.symbols):
            cb.setChecked(True)
        for cb in (self.upper, self.lower, self.digits, self.symbols, self.ambiguous):
            cb.toggled.connect(self.generate)
            inner.addWidget(cb)
        self.error = label("", "error")
        inner.addWidget(self.error)
        layout.addWidget(box)
        layout.addStretch()

        self.spin.setValue(20)

    def generate(self) -> None:
        try:
            pw = generate_password(
                self.spin.value(), self.upper.isChecked(), self.lower.isChecked(),
                self.digits.isChecked(), self.symbols.isChecked(), self.ambiguous.isChecked(),
            )
        except ValueError as exc:
            self.error.setText(str(exc))
            self.output.clear()
            self.strength.update_for("")
            return
        self.error.setText("")
        self.output.setText(pw)
        self.strength.update_for(pw)

    def _copy(self) -> None:
        if self.output.text():
            self._clipboard.copy(self.output.text())
            self._notify(f"Mot de passe copié. Le presse-papiers sera vidé dans {self._clipboard.delay_seconds} s.")

    def clear_sensitive(self) -> None:
        self.output.clear()
