"""
Algorithm Selection Screen.
Displays implemented algorithms (K-Means Clustering, Monte Carlo Simulation)
and clearly marks Graph Processing as a planned/unimplemented feature.
"""
from typing import Dict

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.algorithm_factory import AlgorithmFactory, AlgorithmSpec
from gui.theme import TOKENS
from gui.widgets import CardFrame, StatusBadge, make_screen_header


def _draw_algo_icon(kind: str, accent: str) -> QPixmap:
    """Render a crisp geometric icon pixmap for each algorithm."""
    pix = QPixmap(52, 52)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)

    color = QColor(accent)
    p.setBrush(QColor(accent).darker(280))
    p.setPen(QPen(color, 1.8))
    p.drawRoundedRect(2, 2, 48, 48, 12, 12)

    p.setBrush(color)
    p.setPen(QPen(color, 2))
    if kind == "clusters":
        for x, y, r in [(16, 17, 4), (21, 13, 2.5), (14, 24, 2.5), (34, 18, 4), (37, 25, 2.5), (25, 35, 4), (31, 37, 2.5)]:
            p.drawEllipse(int(x - r), int(y - r), int(2 * r), int(2 * r))
    elif kind == "dice":
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(13, 13, 26, 26, 5, 5)
        p.setBrush(color)
        for x, y in [(19, 19), (26, 26), (33, 33), (19, 33), (33, 19)]:
            p.drawEllipse(x - 2, y - 2, 4, 4)
    else:  # graph
        pts = [(16, 16), (36, 16), (26, 28), (16, 37), (36, 37)]
        for a, b in [(0, 2), (1, 2), (2, 3), (2, 4), (0, 1)]:
            p.drawLine(pts[a][0], pts[a][1], pts[b][0], pts[b][1])
        for x, y in pts:
            p.drawEllipse(x - 3, y - 3, 6, 6)
    p.end()
    return pix


class AlgorithmCard(CardFrame):
    """Interactive selection card for a single computational algorithm."""

    selected_requested = Signal(str)

    def __init__(self, spec: AlgorithmSpec, parent=None):
        super().__init__(role="card_selectable", parent=parent)
        self.spec = spec
        self._is_selected = False
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        # Header row: icon + title + status badge
        top = QHBoxLayout()
        top.setSpacing(12)

        icon_lbl = QLabel()
        accent = TOKENS["accent"] if self.spec.implemented else TOKENS["text_muted"]
        icon_lbl.setPixmap(_draw_algo_icon(self.spec.icon, accent))
        icon_lbl.setFixedSize(52, 52)
        top.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        cat_lbl = QLabel(self.spec.category.upper())
        cat_lbl.setProperty("role", "muted")
        cat_lbl.setStyleSheet("font-size: 10px; font-weight: 700; letter-spacing: 0.7px;")
        title_col.addWidget(cat_lbl)

        name_lbl = QLabel(self.spec.name)
        name_lbl.setStyleSheet("font-size: 16px; font-weight: 700;")
        title_col.addWidget(name_lbl)
        top.addLayout(title_col, 1)

        badge_lvl = "success" if self.spec.implemented else "warning"
        self.badge = StatusBadge(self.spec.status_label, badge_lvl)
        top.addWidget(self.badge, 0, Qt.AlignTop)

        layout.addLayout(top)

        desc = QLabel(self.spec.description)
        desc.setWordWrap(True)
        desc.setProperty("role", "muted")
        layout.addWidget(desc)

        # Parameters box
        params_box = CardFrame("card_elevated")
        p_layout = QVBoxLayout(params_box)
        p_layout.setContentsMargins(12, 10, 12, 10)
        p_layout.setSpacing(4)

        p_hdr = QLabel("SUPPORTED CONFIGURATION" if self.spec.implemented else "IMPLEMENTATION STATUS")
        p_hdr.setProperty("role", "muted")
        p_hdr.setStyleSheet("font-size: 10px; font-weight: 700; letter-spacing: 0.6px;")
        p_layout.addWidget(p_hdr)

        if self.spec.implemented:
            for item in self.spec.supported_params:
                lbl = QLabel(f"• {item}")
                lbl.setWordWrap(True)
                lbl.setStyleSheet("font-size: 12px;")
                p_layout.addWidget(lbl)
        else:
            lbl = QLabel(self.spec.notes)
            lbl.setWordWrap(True)
            lbl.setStyleSheet(f"font-size: 12px; color: {TOKENS['warning']};")
            p_layout.addWidget(lbl)

        layout.addWidget(params_box, 1)

        if self.spec.implemented and self.spec.notes:
            note = QLabel(self.spec.notes)
            note.setWordWrap(True)
            note.setStyleSheet(f"font-size: 11px; color: {TOKENS['info']};")
            layout.addWidget(note)

        # Footer action
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.select_btn = QPushButton(
            "Select Algorithm" if self.spec.implemented else "Planned Feature (Unavailable)"
        )
        self.select_btn.setMinimumHeight(36)
        if self.spec.implemented:
            self.select_btn.setProperty("role", "primary")
            self.select_btn.clicked.connect(lambda: self.selected_requested.emit(self.spec.id))
        else:
            self.select_btn.setEnabled(False)
        btn_row.addWidget(self.select_btn)
        layout.addLayout(btn_row)

    def set_selected(self, selected: bool) -> None:
        self._is_selected = selected and self.spec.implemented
        self.setProperty("selected", "true" if self._is_selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        if self.spec.implemented:
            self.select_btn.setText("Selected — Configure ▶" if self._is_selected else "Select Algorithm")


class AlgorithmSelectionScreen(QWidget):
    """Screen for choosing the computational algorithm before experiment configuration."""

    algorithm_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._selected_id = "kmeans"
        self._cards: Dict[str, AlgorithmCard] = {}
        self._setup_ui()
        self.set_selected_algorithm("kmeans")

    def _setup_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer.addWidget(scroll)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(20, 18, 20, 20)
        layout.setSpacing(16)
        scroll.setWidget(container)

        layout.addWidget(
            make_screen_header(
                "Algorithm Selection",
                "Choose a computational algorithm backed by the repository's sequential, multicore, and Dask engines.",
            )
        )

        grid = QGridLayout()
        grid.setSpacing(16)

        for idx, spec in enumerate(AlgorithmFactory.list_all()):
            card = AlgorithmCard(spec)
            card.selected_requested.connect(self._on_card_selected)
            self._cards[spec.id] = card
            grid.addWidget(card, idx // 2, idx % 2)

        layout.addLayout(grid)
        layout.addStretch()

    def _on_card_selected(self, algo_id: str) -> None:
        self.set_selected_algorithm(algo_id)
        self.algorithm_selected.emit(algo_id)

    def set_selected_algorithm(self, algo_id: str) -> None:
        self._selected_id = algo_id
        for key, card in self._cards.items():
            card.set_selected(key == algo_id)
