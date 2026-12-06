"""
Matplotlib chart widgets embedded in Qt with Dark Navy & Blue theme styling.
Supports direct drawing into canvas.fig (fast for live updates) and rendering
external Figure objects returned by engines/results.py.
"""
import matplotlib
matplotlib.use("QtAgg")

import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.figure import Figure

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QSizePolicy, QTabWidget, QVBoxLayout, QWidget

from gui.theme import TOKENS


def style_axes(ax, title: str = "", xlabel: str = "", ylabel: str = "") -> None:
    """Apply dark navy styling to a Matplotlib Axes instance."""
    ax.set_facecolor(TOKENS["surface"])
    for spine in ax.spines.values():
        spine.set_color(TOKENS["border_bright"])
        spine.set_linewidth(0.8)
    ax.tick_params(colors=TOKENS["text_secondary"], labelsize=8.5)
    ax.xaxis.label.set_color(TOKENS["text_secondary"])
    ax.yaxis.label.set_color(TOKENS["text_secondary"])
    ax.title.set_color(TOKENS["text"])
    ax.title.set_fontsize(10.5)
    ax.title.set_fontweight("bold")
    if title:
        ax.set_title(title, pad=8)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=9)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=9)
    ax.grid(True, color=TOKENS["border"], linewidth=0.6, alpha=0.55, linestyle="--")
    ax.set_axisbelow(True)


def apply_chart_theme(fig: Figure) -> Figure:
    """Apply dark navy theme colors to a Matplotlib Figure returned by engines/results.py."""
    bg = TOKENS["surface"]
    text_color = TOKENS["text"]
    secondary = TOKENS["text_secondary"]
    border = TOKENS["border_bright"]
    grid = TOKENS["border"]

    fig.set_facecolor(bg)
    fig.set_edgecolor(border)

    for ax in fig.axes:
        ax.set_facecolor(bg)
        for spine in ax.spines.values():
            spine.set_color(border)
            spine.set_linewidth(0.8)
        ax.tick_params(colors=secondary, labelsize=8.5)
        ax.xaxis.label.set_color(secondary)
        ax.yaxis.label.set_color(secondary)
        ax.title.set_color(text_color)
        ax.grid(True, color=grid, linewidth=0.6, alpha=0.55, linestyle="--")
        ax.set_axisbelow(True)

        # Recolor dark bar/text annotations for dark background readability
        for txt in ax.texts:
            txt.set_color(text_color)

        legend = ax.get_legend()
        if legend:
            legend.get_frame().set_facecolor(TOKENS["surface_alt"])
            legend.get_frame().set_edgecolor(border)
            for txt in legend.get_texts():
                txt.set_color(text_color)
                txt.set_fontsize(8.5)
            legend.get_frame().set_alpha(0.85)

    if fig._suptitle:
        fig._suptitle.set_color(text_color)

    return fig


class MatplotlibCanvas(FigureCanvas):
    """Matplotlib canvas embedded in Qt widget."""

    def __init__(self, parent=None, figsize=(7, 4), dpi=100):
        self.fig = Figure(figsize=figsize, dpi=dpi, facecolor=TOKENS["surface"])
        self._base_dpi = dpi
        super().__init__(self.fig)
        self.setParent(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(200, 150)
        self.updateGeometry()
   
    def _sync_figure_size(self, fig: Figure) -> None:
        """Make `fig` exactly as large as this widget."""
        ratio = float(getattr(self, "device_pixel_ratio", 1.0) or 1.0)
        fig._original_dpi = self._base_dpi
        fig.dpi = self._base_dpi * ratio
        w = max(self.width(), 1) * ratio
        h = max(self.height(), 1) * ratio
        fig.set_size_inches(w / fig.dpi, h / fig.dpi, forward=False)

    @staticmethod
    def _relayout(fig: Figure) -> None:
        """tight_layout already reserves room for a suptitle in recent matplotlib."""
        try:
            fig.tight_layout(pad=1.2)
        except Exception:
            pass

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout(self.fig)

    def update_figure(self, new_fig: Figure) -> None:
        """Attach an externally created Figure cleanly and apply dark navy theme."""
        apply_chart_theme(new_fig)
        old_fig = self.fig
        self.fig = new_fig
        self.figure = new_fig
        self._sync_figure_size(new_fig)
        self._relayout(new_fig)
        new_fig.set_canvas(self)
        try:
            if new_fig._suptitle is not None:
                new_fig.tight_layout(rect=(0, 0, 1, 0.80), pad=1.4)
            else:
                new_fig.tight_layout(pad=1.2)
        except Exception:
            pass
        self.draw_idle()
        if old_fig is not None and old_fig is not new_fig:
            try:
                plt.close(old_fig)
            except Exception:
                pass

    def draw_custom(self, draw_fn) -> None:
        """Clear internal figure, run draw_fn(fig), and redraw without leaking Figures."""
        self.fig.clear()
        self.fig.set_facecolor(TOKENS["surface"])
        draw_fn(self.fig)
        self._relayout(self.fig)
        self.draw_idle()

    def clear(self) -> None:
        self.fig.clear()
        self.fig.set_facecolor(TOKENS["surface"])
        self.draw_idle()


class ChartWidget(QWidget):
    """Widget containing a MatplotlibCanvas, optional NavigationToolbar, and empty state."""

    def __init__(self, parent=None, figsize=(7, 4), show_toolbar=False):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(4)

        self.canvas = MatplotlibCanvas(self, figsize=figsize)
        self.layout.addWidget(self.canvas, 1)

        if show_toolbar:
            self.toolbar = NavigationToolbar(self.canvas, self)
            self.toolbar.setStyleSheet(
                f"background-color: {TOKENS['surface_alt']}; color: {TOKENS['text']}; border-radius: 6px;"
            )
            self.layout.addWidget(self.toolbar)
        else:
            self.toolbar = None

        self.empty_label = QLabel("")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setWordWrap(True)
        self.empty_label.setStyleSheet(
            f"color: {TOKENS['text_muted']}; font-size: 12px; padding: 16px;"
        )
        self.empty_label.hide()
        self.layout.addWidget(self.empty_label)

    def update_chart(self, fig: Figure) -> None:
        if fig is None or len(fig.axes) == 0:
            self.show_empty("Not enough data for this chart.")
            return
        self.empty_label.hide()
        self.canvas.show()
        self.canvas.update_figure(fig)

    def draw_custom(self, draw_fn) -> None:
        self.empty_label.hide()
        self.canvas.show()
        self.canvas.draw_custom(draw_fn)

    def show_empty(self, message: str) -> None:
        self.canvas.clear()
        self.canvas.hide()
        self.empty_label.setText(message)
        self.empty_label.show()

    def clear(self, message: str = "") -> None:
        if message:
            self.show_empty(message)
        else:
            self.empty_label.hide()
            self.canvas.show()
            self.canvas.clear()


class ChartTabWidget(QWidget):
    """Tab widget for displaying multiple charts."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tab_widget = QTabWidget(self)
        self.tab_widget.setTabsClosable(False)
        self.tab_widget.setMovable(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.tab_widget)
        self.chart_widgets = {}

    def add_chart(self, name: str, fig: Figure = None, show_toolbar=True) -> ChartWidget:
        chart_widget = ChartWidget(show_toolbar=show_toolbar)
        if fig is not None:
            chart_widget.update_chart(fig)
        self.tab_widget.addTab(chart_widget, name)
        self.chart_widgets[name] = chart_widget
        return chart_widget

    def update_chart(self, name: str, fig: Figure) -> None:
        if name in self.chart_widgets:
            self.chart_widgets[name].update_chart(fig)
        else:
            self.add_chart(name, fig)

    def clear_all(self) -> None:
        self.tab_widget.clear()
        self.chart_widgets.clear()
