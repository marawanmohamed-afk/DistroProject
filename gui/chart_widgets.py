"""
Matplotlib chart widgets embedded in Qt.
Provides reusable canvas for displaying charts from engines.results.
"""
import matplotlib
matplotlib.use('QtAgg')

from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavigationToolbar

from PySide6.QtWidgets import QWidget, QVBoxLayout, QSizePolicy
from PySide6.QtCore import Qt

import matplotlib.pyplot as plt


class MatplotlibCanvas(FigureCanvas):
    """Matplotlib canvas embedded in Qt widget."""
    
    def __init__(self, parent=None, figsize=(10, 5), dpi=100):
        self.fig = Figure(figsize=figsize, dpi=dpi, tight_layout=True)
        super().__init__(self.fig)
        self.setParent(parent)
        
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.updateGeometry()
    
    def update_figure(self, new_fig: Figure):
        """Replace current figure with new one."""
        self.fig.clear()
        
        # Copy axes from new figure to our figure
        for ax in new_fig.axes:
            new_ax = self.fig.add_subplot(ax.get_subplotspec())
            self._copy_axis(ax, new_ax)
        
        # Copy suptitle if exists
        if new_fig._suptitle:
            self.fig.suptitle(new_fig._suptitle.get_text())
        
        self.draw()
    
    def _copy_axis(self, src_ax, dst_ax):
        """Copy all artists and properties from source axis to destination."""
        # Copy data artists
        for artist in src_ax.get_children():
            if hasattr(artist, 'get_label'):
                try:
                    dst_ax.add_artist(artist)
                except Exception:
                    pass
        
        # Copy lines
        for line in src_ax.get_lines():
            dst_ax.plot(
                line.get_xdata(), line.get_ydata(),
                label=line.get_label(),
                color=line.get_color(),
                linestyle=line.get_linestyle(),
                marker=line.get_marker(),
                markersize=line.get_markersize(),
                linewidth=line.get_linewidth()
            )
        
        # Copy bars
        for container in src_ax.containers:
            if hasattr(container, 'patches'):
                for patch in container.patches:
                    dst_ax.add_patch(patch)
        
        # Copy barh (horizontal bars for Gantt)
        for collection in src_ax.collections:
            dst_ax.add_collection(collection)
        
        # Copy axis properties
        dst_ax.set_title(src_ax.get_title())
        dst_ax.set_xlabel(src_ax.get_xlabel())
        dst_ax.set_ylabel(src_ax.get_ylabel())
        dst_ax.set_xlim(src_ax.get_xlim())
        dst_ax.set_ylim(src_ax.get_ylim())
        dst_ax.set_xscale(src_ax.get_xscale())
        dst_ax.set_yscale(src_ax.get_yscale())
        
        # Copy grid
        dst_ax.grid(src_ax.xaxis._gridOnMajor, alpha=0.3)
        
        # Copy legend
        handles, labels = src_ax.get_legend_handles_labels()
        if handles:
            dst_ax.legend(handles, labels)
        
        # Copy ticks
        dst_ax.set_xticks(src_ax.get_xticks())
        dst_ax.set_xticklabels(src_ax.get_xticklabels())
        dst_ax.set_yticks(src_ax.get_yticks())
        dst_ax.set_yticklabels(src_ax.get_yticklabels())


class ChartWidget(QWidget):
    """Widget containing a matplotlib canvas with optional toolbar."""
    
    def __init__(self, parent=None, figsize=(10, 5), show_toolbar=True):
        super().__init__(parent)
        
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(2)
        
        self.canvas = MatplotlibCanvas(self, figsize=figsize)
        self.layout.addWidget(self.canvas)
        
        if show_toolbar:
            self.toolbar = NavigationToolbar(self.canvas, self)
            self.layout.addWidget(self.toolbar)
        else:
            self.toolbar = None
    
    def update_chart(self, fig: Figure):
        """Update the displayed chart."""
        self.canvas.update_figure(fig)
    
    def clear(self):
        """Clear the chart."""
        self.canvas.fig.clear()
        self.canvas.draw()


class ChartTabWidget(QWidget):
    """Tab widget for displaying multiple charts."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        from PySide6.QtWidgets import QTabWidget
        
        self.tab_widget = QTabWidget(self)
        self.tab_widget.setTabsClosable(False)
        self.tab_widget.setMovable(True)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.tab_widget)
        
        self.chart_widgets = {}
    
    def add_chart(self, name: str, fig: Figure = None, show_toolbar=True):
        """Add a chart tab."""
        chart_widget = ChartWidget(show_toolbar=show_toolbar)
        if fig:
            chart_widget.update_chart(fig)
        
        index = self.tab_widget.addTab(chart_widget, name)
        self.chart_widgets[name] = chart_widget
        return chart_widget
    
    def update_chart(self, name: str, fig: Figure):
        """Update an existing chart tab."""
        if name in self.chart_widgets:
            self.chart_widgets[name].update_chart(fig)
        else:
            self.add_chart(name, fig)
    
    def remove_chart(self, name: str):
        """Remove a chart tab."""
        if name in self.chart_widgets:
            widget = self.chart_widgets[name]
            index = self.tab_widget.indexOf(widget)
            if index >= 0:
                self.tab_widget.removeTab(index)
            del self.chart_widgets[name]
    
    def clear_all(self):
        """Remove all chart tabs."""
        self.tab_widget.clear()
        self.chart_widgets.clear()


def create_chart_canvas(fig: Figure = None, parent=None, figsize=(10, 5)) -> MatplotlibCanvas:
    """Factory function to create a chart canvas."""
    canvas = MatplotlibCanvas(parent, figsize=figsize)
    if fig:
        canvas.update_figure(fig)
    return canvas