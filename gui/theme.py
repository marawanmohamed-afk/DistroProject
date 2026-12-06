"""
Dark Navy & Blue Theme System for the Distributed Computing Management System.
Enforces Fusion style, dark navy QPalette, QSS tokens, and Matplotlib dark-navy helpers.
"""
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

TOKENS = {
    # Surfaces
    "bg": "#081120",              # Deep navy application background
    "sidebar": "#0b1629",         # Sidebar navigation surface
    "surface": "#101d35",         # Card / group container
    "surface_alt": "#162645",     # Elevated / table alt row / input bg
    "surface_hover": "#1c3158",   # Hover surface
    "border": "#22365c",          # Subtle navy border
    "border_bright": "#33528a",   # Highlighted border

    # Text
    "text": "#f1f5f9",            # Primary crisp light slate
    "text_secondary": "#cbd5e1",  # Secondary labels
    "text_muted": "#8da2c0",      # Muted / caption text
    "text_on_primary": "#ffffff",
    "text_on_success": "#ffffff",
    "text_on_warning": "#081120",
    "text_on_danger": "#ffffff",
    "text_on_info": "#081120",

    # Brand & Accents
    "primary": "#2563eb",         # Electric cobalt blue
    "primary_hover": "#3b82f6",
    "primary_pressed": "#1d4ed8",
    "primary_disabled": "#1e3a6e",
    "accent": "#38bdf8",          # Sky cyan accent
    "accent_soft": "#132c54",

    # Semantic status
    "success": "#10b981",
    "success_hover": "#34d399",
    "success_pressed": "#059669",
    "success_disabled": "#134e4a",

    "warning": "#f59e0b",
    "warning_hover": "#fbbf24",
    "warning_pressed": "#d97706",
    "warning_disabled": "#78350f",

    "danger": "#ef4444",
    "danger_hover": "#f87171",
    "danger_pressed": "#dc2626",
    "danger_disabled": "#7f1d1d",

    "info": "#38bdf8",
    "info_hover": "#7dd3fc",
    "info_pressed": "#0284c7",
    "info_disabled": "#164e63",

    # Selection
    "selection_bg": "#1e40af",
    "selection_text": "#ffffff",

    # Chart palette
    "chart_series": [
        "#38bdf8",  # Sky cyan
        "#3b82f6",  # Royal blue
        "#10b981",  # Emerald
        "#f59e0b",  # Amber
        "#a855f7",  # Violet
        "#f43f5e",  # Rose
    ],
}


def make_palette() -> QPalette:
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(TOKENS["bg"]))
    pal.setColor(QPalette.WindowText, QColor(TOKENS["text"]))
    pal.setColor(QPalette.Base, QColor(TOKENS["surface_alt"]))
    pal.setColor(QPalette.AlternateBase, QColor(TOKENS["surface"]))
    pal.setColor(QPalette.ToolTipBase, QColor(TOKENS["surface_alt"]))
    pal.setColor(QPalette.ToolTipText, QColor(TOKENS["text"]))
    pal.setColor(QPalette.Text, QColor(TOKENS["text"]))
    pal.setColor(QPalette.PlaceholderText, QColor(TOKENS["text_muted"]))
    pal.setColor(QPalette.Button, QColor(TOKENS["surface_alt"]))
    pal.setColor(QPalette.ButtonText, QColor(TOKENS["text"]))
    pal.setColor(QPalette.BrightText, QColor(TOKENS["text_on_primary"]))
    pal.setColor(QPalette.Highlight, QColor(TOKENS["selection_bg"]))
    pal.setColor(QPalette.HighlightedText, QColor(TOKENS["selection_text"]))
    pal.setColor(QPalette.Disabled, QPalette.WindowText, QColor(TOKENS["text_muted"]))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor(TOKENS["text_muted"]))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(TOKENS["text_muted"]))
    return pal


def make_qss() -> str:
    t = TOKENS
    return f"""
QWidget {{
    color: {t["text"]};
    background-color: {t["bg"]};
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}}

QMainWindow {{
    background-color: {t["bg"]};
}}

/* ===== Sidebar ===== */
QFrame#Sidebar {{
    background-color: {t["sidebar"]};
    border-right: 1px solid {t["border"]};
}}
QFrame#TopBar {{
    background-color: {t["sidebar"]};
    border-bottom: 1px solid {t["border"]};
}}
QPushButton[role="nav"] {{
    background-color: transparent;
    color: {t["text_secondary"]};
    border: none;
    border-left: 3px solid transparent;
    border-radius: 8px;
    padding: 10px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
}}
QPushButton[role="nav"]:hover {{
    background-color: {t["surface_alt"]};
    color: {t["text"]};
}}
QPushButton[role="nav"][active="true"] {{
    background-color: {t["accent_soft"]};
    color: {t["accent"]};
    border-left: 3px solid {t["accent"]};
    font-weight: 600;
}}

/* ===== Cards & Containers ===== */
QFrame[role="card"] {{
    background-color: {t["surface"]};
    border: 1px solid {t["border"]};
    border-radius: 12px;
}}
QFrame[role="card_elevated"] {{
    background-color: {t["surface_alt"]};
    border: 1px solid {t["border_bright"]};
    border-radius: 12px;
}}
QFrame[role="card_selectable"] {{
    background-color: {t["surface"]};
    border: 1px solid {t["border"]};
    border-radius: 14px;
}}
QFrame[role="card_selectable"]:hover {{
    border-color: {t["primary_hover"]};
    background-color: {t["surface_alt"]};
}}
QFrame[role="card_selectable"][selected="true"] {{
    background-color: {t["accent_soft"]};
    border: 2px solid {t["accent"]};
}}

QGroupBox {{
    background-color: {t["surface"]};
    border: 1px solid {t["border"]};
    border-radius: 10px;
    margin-top: 14px;
    padding: 14px 12px 12px 12px;
    font-weight: 600;
    color: {t["accent"]};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 14px;
    padding: 0 6px;
    color: {t["accent"]};
    background-color: {t["surface"]};
    border-radius: 4px;
}}
QGroupBox * {{
    font-weight: normal;
}}

/* ===== Labels ===== */
QLabel {{
    background-color: transparent;
    color: {t["text"]};
}}
QLabel[role="muted"] {{
    color: {t["text_muted"]};
}}
QLabel[role="title"] {{
    font-size: 20px;
    font-weight: 700;
    color: {t["text"]};
}}
QLabel[role="subtitle"] {{
    font-size: 13px;
    color: {t["text_muted"]};
}}
QLabel[role="section"] {{
    font-size: 14px;
    font-weight: 600;
    color: {t["text"]};
}}
QLabel[role="kpi_value"] {{
    font-size: 22px;
    font-weight: 700;
    color: {t["text"]};
}}
QLabel#MetricLabel {{
    background-color: {t["surface_alt"]};
    border: 1px solid {t["border"]};
    border-radius: 6px;
    padding: 5px 10px;
    color: {t["accent"]};
    font-weight: 600;
}}

/* ===== Badges ===== */
QLabel[badge="success"] {{
    background-color: #064e3b;
    color: #6ee7b7;
    border: 1px solid #10b981;
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 600;
}}
QLabel[badge="warning"] {{
    background-color: #451a03;
    color: #fcd34d;
    border: 1px solid #f59e0b;
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 600;
}}
QLabel[badge="danger"] {{
    background-color: #450a0a;
    color: #fca5a5;
    border: 1px solid #ef4444;
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 600;
}}
QLabel[badge="info"] {{
    background-color: #0c2d48;
    color: #7dd3fc;
    border: 1px solid #38bdf8;
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 600;
}}
QLabel[badge="muted"] {{
    background-color: #1e293b;
    color: #94a3b8;
    border: 1px solid #334155;
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 600;
}}

/* ===== Buttons ===== */
QPushButton {{
    background-color: {t["surface_alt"]};
    color: {t["text"]};
    border: 1px solid {t["border_bright"]};
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 500;
}}
QPushButton:hover {{
    background-color: {t["surface_hover"]};
    border-color: {t["accent"]};
}}
QPushButton:pressed {{
    background-color: {t["primary_pressed"]};
    color: {t["text_on_primary"]};
}}
QPushButton:disabled {{
    background-color: {t["surface"]};
    color: {t["text_muted"]};
    border-color: {t["border"]};
}}

QPushButton[role="primary"] {{
    background-color: {t["primary"]};
    color: {t["text_on_primary"]};
    border: none;
    font-weight: 600;
}}
QPushButton[role="primary"]:hover {{
    background-color: {t["primary_hover"]};
}}
QPushButton[role="primary"]:pressed {{
    background-color: {t["primary_pressed"]};
}}
QPushButton[role="primary"]:disabled {{
    background-color: {t["primary_disabled"]};
    color: {t["text_muted"]};
}}

QPushButton[role="destructive"] {{
    background-color: {t["danger"]};
    color: {t["text_on_danger"]};
    border: none;
    font-weight: 600;
}}
QPushButton[role="destructive"]:hover {{
    background-color: {t["danger_hover"]};
}}
QPushButton[role="destructive"]:disabled {{
    background-color: {t["danger_disabled"]};
    color: {t["text_muted"]};
}}

QPushButton[role="warning"] {{
    background-color: {t["warning"]};
    color: {t["text_on_warning"]};
    border: none;
    font-weight: 600;
}}
QPushButton[role="warning"]:hover {{
    background-color: {t["warning_hover"]};
}}
QPushButton[role="warning"]:disabled {{
    background-color: {t["warning_disabled"]};
    color: {t["text_muted"]};
}}

/* ===== Inputs ===== */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit {{
    background-color: {t["surface_alt"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 7px;
    padding: 6px 10px;
    selection-background-color: {t["selection_bg"]};
    selection-color: {t["selection_text"]};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QTextEdit:focus {{
    border-color: {t["accent"]};
}}
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
    background-color: {t["surface"]};
    color: {t["text_muted"]};
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox::down-arrow {{
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid {t["text_secondary"]};
    margin-right: 8px;
}}
QComboBox QAbstractItemView {{
    background-color: {t["surface_alt"]};
    color: {t["text"]};
    border: 1px solid {t["border_bright"]};
    selection-background-color: {t["primary"]};
    selection-color: {t["text_on_primary"]};
    outline: none;
}}

/* ===== Radio / Check ===== */
QRadioButton, QCheckBox {{
    color: {t["text"]};
    spacing: 8px;
    background-color: transparent;
}}
QRadioButton::indicator, QCheckBox::indicator {{
    width: 17px;
    height: 17px;
    border: 2px solid {t["border_bright"]};
    background-color: {t["surface_alt"]};
}}
QRadioButton::indicator {{
    border-radius: 9px;
}}
QRadioButton::indicator:checked {{
    border-color: {t["accent"]};
    background-color: {t["primary"]};
}}
QCheckBox::indicator {{
    border-radius: 5px;
}}
QCheckBox::indicator:checked {{
    background-color: {t["primary"]};
    border-color: {t["accent"]};
    image: url(data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMiIgaGVpZ2h0PSI5IiB2aWV3Qm94PSIwIDAgMTIgOSI+PHBhdGggZmlsbD0id2hpdGUiIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPjwvc3ZnPg==);
}}

/* ===== Progress Bar ===== */
QProgressBar {{
    background-color: {t["surface_alt"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 8px;
    text-align: center;
    font-weight: 600;
    height: 24px;
}}
QProgressBar::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {t["primary"]}, stop:1 {t["accent"]});
    border-radius: 7px;
}}

/* ===== Tables & Lists ===== */
QListWidget, QTableView, QTableWidget {{
    background-color: {t["surface"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 8px;
    gridline-color: {t["border"]};
    alternate-background-color: {t["surface_alt"]};
    selection-background-color: {t["selection_bg"]};
    selection-color: {t["selection_text"]};
    outline: none;
}}
QListWidget::item {{
    padding: 5px 8px;
    border-radius: 4px;
}}
QHeaderView::section {{
    background-color: {t["surface_alt"]};
    color: {t["accent"]};
    border: none;
    border-bottom: 1px solid {t["border_bright"]};
    border-right: 1px solid {t["border"]};
    padding: 8px 10px;
    font-weight: 600;
}}
QTableView::item, QTableWidget::item {{
    padding: 6px 8px;
}}

/* ===== Tab Widget ===== */
QTabWidget::pane {{
    border: 1px solid {t["border"]};
    border-radius: 10px;
    background-color: {t["surface"]};
    padding: 6px;
}}
QTabBar::tab {{
    background-color: {t["surface_alt"]};
    color: {t["text_secondary"]};
    border: 1px solid {t["border"]};
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    padding: 8px 16px;
    margin-right: 4px;
    font-weight: 500;
}}
QTabBar::tab:selected {{
    background-color: {t["surface"]};
    color: {t["accent"]};
    border-color: {t["border_bright"]};
    font-weight: 600;
}}
QTabBar::tab:hover:!selected {{
    background-color: {t["surface_hover"]};
    color: {t["text"]};
}}

/* ===== Scroll Bars ===== */
QScrollBar:vertical {{
    background-color: {t["bg"]};
    width: 10px;
    border: none;
}}
QScrollBar::handle:vertical {{
    background-color: {t["border_bright"]};
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background-color: {t["primary_hover"]};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar:horizontal {{
    background-color: {t["bg"]};
    height: 10px;
    border: none;
}}
QScrollBar::handle:horizontal {{
    background-color: {t["border_bright"]};
    border-radius: 5px;
    min-width: 30px;
}}
QScrollBar::handle:horizontal:hover {{
    background-color: {t["primary_hover"]};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

/* ===== Status Bar & Menus ===== */
QStatusBar {{
    background-color: {t["sidebar"]};
    color: {t["text_secondary"]};
    border-top: 1px solid {t["border"]};
}}
QMenuBar {{
    background-color: {t["sidebar"]};
    color: {t["text"]};
    border-bottom: 1px solid {t["border"]};
}}
QMenuBar::item {{
    padding: 6px 12px;
    background: transparent;
}}
QMenuBar::item:selected {{
    background-color: {t["surface_alt"]};
    color: {t["accent"]};
}}
QMenu {{
    background-color: {t["surface_alt"]};
    color: {t["text"]};
    border: 1px solid {t["border_bright"]};
    border-radius: 6px;
}}
QMenu::item {{
    padding: 6px 24px;
}}
QMenu::item:selected {{
    background-color: {t["primary"]};
    color: {t["text_on_primary"]};
}}
QToolTip {{
    background-color: {t["surface_alt"]};
    color: {t["text"]};
    border: 1px solid {t["border_bright"]};
    border-radius: 6px;
    padding: 5px 9px;
}}
"""


def apply_theme(app: QApplication) -> None:
    """Apply Fusion style, dark navy QPalette, and QSS to the application."""
    app.setStyle("Fusion")
    app.setPalette(make_palette())
    app.setStyleSheet(make_qss())


def get_token(name: str) -> str:
    return TOKENS.get(name, "")


def get_system_fixed_font() -> QFont:
    font = QFontDatabase.systemFont(QFontDatabase.FixedFont)
    if font.pointSize() < 9:
        font.setPointSize(9)
    return font
