"""
Theme system for Distributed Computing Benchmark GUI.
Light theme only, forced via Fusion style. Every background has paired text color.
"""
from PySide6.QtGui import QPalette, QColor
from PySide6.QtWidgets import QApplication

# Flat token dict - light theme only
TOKENS = {
    # Base surfaces
    "bg": "#f8f9fa",           # Main window background
    "surface": "#ffffff",      # Card/group background
    "surface_alt": "#f1f3f5",  # Alternate rows, secondary surfaces
    "border": "#dee2e6",       # Borders, dividers

    # Text
    "text": "#212529",         # Primary text
    "text_muted": "#6c757d",   # Secondary/helper text
    "text_on_primary": "#ffffff",  # Text on primary bg
    "text_on_success": "#ffffff",  # Text on success bg
    "text_on_warning": "#212529",  # Text on warning bg
    "text_on_danger": "#ffffff",   # Text on danger bg
    "text_on_info": "#ffffff",     # Text on info bg

    # Semantic status colors (with paired text)
    "primary": "#2b3a55",
    "primary_hover": "#3a4f7a",
    "primary_pressed": "#1e2d44",
    "primary_disabled": "#6a7a9a",

    "success": "#27ae60",
    "success_hover": "#2ecc71",
    "success_pressed": "#1e8a49",
    "success_disabled": "#8fd6a3",

    "warning": "#e67e22",
    "warning_hover": "#f39c12",
    "warning_pressed": "#d35400",
    "warning_disabled": "#f5b76e",

    "danger": "#c0392b",
    "danger_hover": "#e74c3c",
    "danger_pressed": "#a93226",
    "danger_disabled": "#e5a8a3",

    "info": "#2980b9",
    "info_hover": "#3498db",
    "info_pressed": "#1c6ba0",
    "info_disabled": "#8ecae6",

    # Selection
    "selection_bg": "#d6eaff",
    "selection_text": "#1a3a5c",
}

def make_palette() -> QPalette:
    """Create QPalette from tokens for non-QSS widgets."""
    pal = QPalette()
    # Window / Base / AlternateBase
    pal.setColor(QPalette.Window, QColor(TOKENS["bg"]))
    pal.setColor(QPalette.Base, QColor(TOKENS["surface"]))
    pal.setColor(QPalette.AlternateBase, QColor(TOKENS["surface_alt"]))
    # Text
    pal.setColor(QPalette.WindowText, QColor(TOKENS["text"]))
    pal.setColor(QPalette.Text, QColor(TOKENS["text"]))
    pal.setColor(QPalette.PlaceholderText, QColor(TOKENS["text_muted"]))
    # Button
    pal.setColor(QPalette.Button, QColor(TOKENS["surface"]))
    pal.setColor(QPalette.ButtonText, QColor(TOKENS["text"]))
    pal.setColor(QPalette.BrightText, QColor(TOKENS["text_on_primary"]))
    # Highlight (selection)
    pal.setColor(QPalette.Highlight, QColor(TOKENS["selection_bg"]))
    pal.setColor(QPalette.HighlightedText, QColor(TOKENS["selection_text"]))
    # Disabled
    pal.setColor(QPalette.Disabled, QPalette.WindowText, QColor(TOKENS["text_muted"]))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor(TOKENS["text_muted"]))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(TOKENS["text_muted"]))
    pal.setColor(QPalette.Disabled, QPalette.Base, QColor(TOKENS["surface_alt"]))
    pal.setColor(QPalette.Disabled, QPalette.Window, QColor(TOKENS["bg"]))
    return pal

# QSS stylesheet using tokens
def make_qss() -> str:
    """Generate QSS string from tokens."""
    t = TOKENS
    return f"""
/* ===== Base ===== */
QWidget {{
    color: {t["text"]};
    background-color: {t["bg"]};
    font-family: inherit;
    font-size: 13px;
}}

/* ===== Main Window ===== */
QMainWindow {{
    background-color: {t["bg"]};
}}

/* ===== Group Box ===== */
QGroupBox {{
    background-color: {t["surface"]};
    border: 1px solid {t["border"]};
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 10px;
    font-weight: bold;
    color: {t["text"]};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
    color: {t["text"]};
}}
QGroupBox * {{
    font-weight: normal;
}}

/* ===== Labels ===== */
QLabel {{
    color: {t["text"]};
    background-color: transparent;
}}
QLabel[role="muted"] {{
    color: {t["text_muted"]};
}}

/* ===== MetricLabel (custom class) ===== */
QLabel#MetricLabel {{
    background-color: {t["surface_alt"]};
    border: 1px solid {t["border"]};
    border-radius: 4px;
    padding: 4px 8px;
    color: {t["text"]};
    font-family: inherit;
}}

/* ===== Buttons ===== */
QPushButton {{
    background-color: {t["surface"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 4px;
    padding: 6px 12px;
    font-weight: normal;
}}
QPushButton:hover {{
    background-color: {t["surface_alt"]};
    border-color: {t["primary"]};
}}
QPushButton:pressed {{
    background-color: {t["primary_pressed"]};
    color: {t["text_on_primary"]};
    border-color: {t["primary"]};
}}
QPushButton:disabled {{
    background-color: {t["surface_alt"]};
    color: {t["text_muted"]};
    border-color: {t["border"]};
}}

/* Role-based buttons */
QPushButton[role="primary"] {{
    background-color: {t["primary"]};
    color: {t["text_on_primary"]};
    border: none;
    font-weight: bold;
}}
QPushButton[role="primary"]:hover {{
    background-color: {t["primary_hover"]};
}}
QPushButton[role="primary"]:pressed {{
    background-color: {t["primary_pressed"]};
}}
QPushButton[role="primary"]:disabled {{
    background-color: {t["primary_disabled"]};
    color: {t["text_on_primary"]};
}}

QPushButton[role="destructive"] {{
    background-color: {t["danger"]};
    color: {t["text_on_danger"]};
    border: none;
    font-weight: bold;
}}
QPushButton[role="destructive"]:hover {{
    background-color: {t["danger_hover"]};
}}
QPushButton[role="destructive"]:pressed {{
    background-color: {t["danger_pressed"]};
}}
QPushButton[role="destructive"]:disabled {{
    background-color: {t["danger_disabled"]};
    color: {t["text_on_danger"]};
}}

QPushButton[role="warning"] {{
    background-color: {t["warning"]};
    color: {t["text_on_warning"]};
    border: none;
    font-weight: bold;
}}
QPushButton[role="warning"]:hover {{
    background-color: {t["warning_hover"]};
}}
QPushButton[role="warning"]:pressed {{
    background-color: {t["warning_pressed"]};
}}
QPushButton[role="warning"]:disabled {{
    background-color: {t["warning_disabled"]};
    color: {t["text_on_warning"]};
}}

/* ===== Line Edits / Spin Boxes / Combo Boxes ===== */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: {t["surface"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 4px;
    padding: 4px 8px;
    selection-background-color: {t["selection_bg"]};
    selection-color: {t["selection_text"]};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: {t["primary"]};
}}
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
    background-color: {t["surface_alt"]};
    color: {t["text_muted"]};
    border-color: {t["border"]};
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox::down-arrow {{
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 5px solid {t["text"]};
    margin-right: 8px;
}}
QComboBox:disabled::down-arrow {{
    border-top-color: {t["text_muted"]};
}}
QComboBox QAbstractItemView {{
    background-color: {t["surface"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    selection-background-color: {t["selection_bg"]};
    selection-color: {t["selection_text"]};
    outline: none;
}}

/* ===== Radio / Check ===== */
QRadioButton, QCheckBox {{
    color: {t["text"]};
    spacing: 6px;
}}
QRadioButton::indicator, QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 2px solid {t["border"]};
    border-radius: 8px;
    background-color: {t["surface"]};
}}
QRadioButton::indicator:checked {{
    border-color: {t["primary"]};
    background-color: {t["primary"]};
}}
QCheckBox::indicator {{
    border-radius: 4px;
}}
QCheckBox::indicator:checked {{
    background-color: {t["primary"]};
    border-color: {t["primary"]};
    image: url(data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMiIgaGVpZ2h0PSI5IiB2aWV3Qm94PSIwIDAgMTIgOSI+PHBhdGggZmlsbD0id2hpdGUiIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPjwvc3ZnPg==);
}}
QRadioButton:disabled, QCheckBox:disabled {{
    color: {t["text_muted"]};
}}

/* ===== Progress Bar ===== */
QProgressBar {{
    background-color: {t["surface_alt"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 4px;
    text-align: center;
    height: 24px;
}}
QProgressBar::chunk {{
    background-color: {t["primary"]};
    border-radius: 3px;
}}

/* ===== List / Table ===== */
QListWidget, QTableView {{
    background-color: {t["surface"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 4px;
    alternate-background-color: {t["surface_alt"]};
    selection-background-color: {t["selection_bg"]};
    selection-color: {t["selection_text"]};
    outline: none;
}}
QListWidget::item {{
    padding: 4px 8px;
}}
QListWidget::item:selected {{
    background-color: {t["selection_bg"]};
    color: {t["selection_text"]};
}}
QHeaderView::section {{
    background-color: {t["surface_alt"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    padding: 6px 8px;
    font-weight: bold;
}}
QTableView::item:selected {{
    background-color: {t["selection_bg"]};
    color: {t["selection_text"]};
}}

/* ===== Scroll Bars ===== */
QScrollBar:vertical {{
    background-color: {t["bg"]};
    width: 10px;
    border: none;
}}
QScrollBar::handle:vertical {{
    background-color: {t["border"]};
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background-color: {t["text_muted"]};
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
    background-color: {t["border"]};
    border-radius: 5px;
    min-width: 30px;
}}
QScrollBar::handle:horizontal:hover {{
    background-color: {t["text_muted"]};
}}

/* ===== Tab Widget ===== */
QTabWidget::pane {{
    border: 1px solid {t["border"]};
    border-radius: 4px;
    background-color: {t["surface"]};
    margin-top: -1px;
}}
QTabBar::tab {{
    background-color: {t["surface_alt"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-bottom: none;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    padding: 8px 16px;
    margin-right: 2px;
}}
QTabBar::tab:selected {{
    background-color: {t["surface"]};
    border-color: {t["border"]};
    color: {t["text"]};
}}
QTabBar::tab:hover:!selected {{
    background-color: {t["bg"]};
}}
QTabBar::tab:disabled {{
    color: {t["text_muted"]};
}}

/* ===== ToolTip ===== */
QToolTip {{
    background-color: {t["surface"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 4px;
    padding: 4px 8px;
}}

/* ===== Status Bar ===== */
QStatusBar {{
    background-color: {t["surface"]};
    color: {t["text"]};
    border-top: 1px solid {t["border"]};
}}

/* ===== Menu Bar ===== */
QMenuBar {{
    background-color: {t["surface"]};
    color: {t["text"]};
    border-bottom: 1px solid {t["border"]};
}}
QMenuBar::item {{
    background-color: transparent;
    padding: 6px 12px;
}}
QMenuBar::item:selected {{
    background-color: {t["selection_bg"]};
    color: {t["selection_text"]};
}}
QMenu {{
    background-color: {t["surface"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 4px;
}}
QMenu::item {{
    padding: 6px 24px;
}}
QMenu::item:selected {{
    background-color: {t["selection_bg"]};
    color: {t["selection_text"]};
}}
QMenu::separator {{
    height: 1px;
    background-color: {t["border"]};
    margin: 4px 8px;
}}
"""

def apply_theme(app: QApplication) -> None:
    """Apply Fusion style, palette, and QSS to the application."""
    app.setStyle("Fusion")
    app.setPalette(make_palette())
    app.setStyleSheet(make_qss())

def get_token(name: str) -> str:
    """Get a single token by name."""
    return TOKENS.get(name, "")

def get_system_fixed_font():
    """Return the system's fixed-width font (monospace)."""
    from PySide6.QtGui import QFontDatabase
    return QFontDatabase.systemFont(QFontDatabase.FixedFont)