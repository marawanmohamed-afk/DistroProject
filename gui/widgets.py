"""
Reusable UI components for the Dark Navy & Blue Distributed Computing GUI.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget


class CardFrame(QFrame):
    """Styled rounded card container."""

    def __init__(self, role: str = "card", parent=None):
        super().__init__(parent)
        self.setProperty("role", role)


class StatCard(CardFrame):
    """KPI card with title, prominent value, and optional subtitle."""

    def __init__(self, title: str, value: str = "0", subtitle: str = "", accent_color: str = "#38bdf8", parent=None):
        super().__init__(role="card", parent=parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        self.title_label = QLabel(title.upper())
        self.title_label.setProperty("role", "muted")
        self.title_label.setStyleSheet("font-size: 11px; font-weight: 600; letter-spacing: 0.6px;")
        layout.addWidget(self.title_label)

        self.value_label = QLabel(value)
        self.value_label.setProperty("role", "kpi_value")
        self.value_label.setStyleSheet(f"font-size: 22px; font-weight: 700; color: {accent_color};")
        layout.addWidget(self.value_label)

        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setProperty("role", "muted")
        self.subtitle_label.setStyleSheet("font-size: 11px;")
        self.subtitle_label.setWordWrap(True)
        layout.addWidget(self.subtitle_label)

    def set_value(self, value: str, subtitle: str = None) -> None:
        self.value_label.setText(value)
        if subtitle is not None:
            self.subtitle_label.setText(subtitle)


class StatusBadge(QLabel):
    """Pill-shaped status indicator."""

    def __init__(self, text: str = "Idle", level: str = "muted", parent=None):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignCenter)
        self.set_level(text, level)

    def set_level(self, text: str, level: str) -> None:
        self.setText(text)
        self.setProperty("badge", level)
        self.style().unpolish(self)
        self.style().polish(self)


def make_screen_header(title: str, subtitle: str = "", right_widget: QWidget = None) -> QWidget:
    """Create a consistent page title header."""
    wrapper = QWidget()
    wrapper.setStyleSheet("background-color: transparent;")
    row = QHBoxLayout(wrapper)
    row.setContentsMargins(0, 0, 0, 4)

    text_col = QVBoxLayout()
    text_col.setSpacing(2)
    title_lbl = QLabel(title)
    title_lbl.setProperty("role", "title")
    text_col.addWidget(title_lbl)

    if subtitle:
        sub_lbl = QLabel(subtitle)
        sub_lbl.setProperty("role", "subtitle")
        sub_lbl.setWordWrap(True)
        text_col.addWidget(sub_lbl)

    row.addLayout(text_col, 1)
    if right_widget is not None:
        row.addWidget(right_widget)
    return wrapper
