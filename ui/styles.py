"""Design system: colors, icon glyphs and the global Qt stylesheet (dark theme)."""
from pathlib import Path

_ASSETS = (Path(__file__).parent / "assets").as_posix()

BG = "#0e1319"
SURFACE = "#151c24"
SURFACE_2 = "#1c2530"
BORDER = "#2a3542"
TEXT = "#e6edf3"
MUTED = "#8d9aab"
ACCENT = "#2fbf8f"
ACCENT_HOVER = "#38d6a1"
DANGER = "#ef5b5b"
WARNING = "#f2b33d"

STRENGTH_COLORS = [DANGER, "#f0803c", WARNING, "#7ccf5a", ACCENT]

# Segoe Fluent Icons (Windows 11) / Segoe MDL2 Assets (Windows 10) glyphs.
ICON_FONT = "Segoe Fluent Icons, Segoe MDL2 Assets"
ICON = {
    "home": "", "list": "", "generator": "", "settings": "",
    "lock": "", "show": "", "hide": "", "copy": "",
    "edit": "", "delete": "", "add": "", "search": "",
    "user": "", "shield": "",
}

STYLESHEET = f"""
* {{ font-family: "Segoe UI"; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QDialog, QWidget#root {{ background: {BG}; }}
QWidget#sidebar {{ background: {SURFACE}; border-right: 1px solid {BORDER}; }}
QFrame#card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-size: 20pt; font-weight: 600; }}
QLabel#h2 {{ font-size: 13pt; font-weight: 600; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#error {{ color: {DANGER}; }}
QLabel#stat {{ font-size: 26pt; font-weight: 600; color: {ACCENT}; }}
QLabel#logo {{ font-size: 15pt; font-weight: 700; }}
QLabel#icon {{ font-family: {ICON_FONT}; }}
QLineEdit, QPlainTextEdit, QSpinBox {{
    background: {SURFACE_2}; border: 1px solid {BORDER}; border-radius: 8px;
    padding: 8px 10px; selection-background-color: {ACCENT}; selection-color: {BG};
}}
QSpinBox {{ padding: 4px 10px; min-height: 30px; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 22px; border: none; background: transparent; }}
QSpinBox::up-arrow {{ image: url("{_ASSETS}/arrow_up.svg"); width: 10px; height: 6px; }}
QSpinBox::down-arrow {{ image: url("{_ASSETS}/arrow_down.svg"); width: 10px; height: 6px; }}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus {{ border: 1px solid {ACCENT}; }}
QLineEdit#bigOutput {{ font-family: Consolas; font-size: 14pt; padding: 12px; }}
QPushButton {{
    background: {SURFACE_2}; border: 1px solid {BORDER}; border-radius: 8px; padding: 8px 16px;
}}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: {MUTED}; border-color: {BORDER}; }}
QPushButton#primary {{ background: {ACCENT}; color: {BG}; border: none; font-weight: 600; }}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#primary:disabled {{ background: {BORDER}; color: {MUTED}; }}
QPushButton#danger {{ background: transparent; color: {DANGER}; border: 1px solid {DANGER}; }}
QPushButton#nav {{
    text-align: left; border: none; border-radius: 8px; padding: 10px 14px; background: transparent;
}}
QPushButton#nav:hover {{ background: {SURFACE_2}; }}
QPushButton#nav:checked {{ background: {SURFACE_2}; color: {ACCENT}; font-weight: 600; }}
QToolButton {{
    font-family: {ICON_FONT}; font-size: 11pt; background: transparent; border: none;
    border-radius: 6px; padding: 6px;
}}
QToolButton:hover {{ background: {BORDER}; }}
QToolButton#dangerIcon:hover {{ color: {DANGER}; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {BORDER}; background: {SURFACE_2}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QProgressBar {{ background: {SURFACE_2}; border: none; border-radius: 3px; max-height: 6px; }}
QTableWidget {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; gridline-color: transparent;
    selection-background-color: {SURFACE_2}; selection-color: {TEXT};
}}
QTableWidget::item {{ border-bottom: 1px solid {BORDER}; padding: 4px; }}
QHeaderView::section {{
    background: {SURFACE}; color: {MUTED}; border: none; border-bottom: 1px solid {BORDER};
    padding: 8px; font-weight: 600;
}}
QSlider::groove:horizontal {{ height: 6px; background: {SURFACE_2}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {ACCENT}; width: 16px; margin: -5px 0; border-radius: 8px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 3px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QMessageBox {{ background: {SURFACE}; }}
QToolTip {{ background: {SURFACE_2}; color: {TEXT}; border: 1px solid {BORDER}; }}
"""
