"""
Matplotlib chart widgets embedded in Qt.
Provides reusable canvas for displaying charts from engines.results.
"""
import io
import matplotlib
matplotlib.use('QtAgg')

from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavigationToolbar

from PySide6.QtWidgets import QWidget, QVBoxLayout, QSizePolicy, QLabel
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap

import matplotlib.pyplot as plt

from gui.theme import TOKENS


def apply_chart_theme(fig: Figure) -> Figure:
    """Apply theme colors to a matplotlib figure (GUI-layer post-processing)."""
    bg = TOKENS["surface"]
    text_color = TOKENS["text"]
    grid = TOKENS["border"]
    border = TOKENS["border"]
    
    fig.set_facecolor(bg)
    fig.set_edgecolor(border)
    
    for ax in fig.axes:
        ax.set_facecolor(bg)
        for spine in ax.spines.values():
            spine.set_color(border)
            spine.set_linewidth(0.8)
        ax.tick_params(colors=text_color, labelsize=9)
        ax.xaxis.label.set_color(text_color)
        ax.yaxis.label.set_color(text_color)
        ax.title.set_color(text_color)
        ax.grid(True, color=grid, linewidth=0.6, alpha=0.5)
        ax.set_axisbelow(True)
        plt.setp(ax.get_xticklabels(), rotation=45, ha='right')
        
        legend = ax.get_legend()
        if legend:
            legend.get_frame().set_facecolor(bg)
            legend.get_frame().set_edgecolor(border)
            for txt in legend.get_texts():
                txt.set_color(text_color)
    
    return fig


def copy_figure_to_canvas(source_fig: Figure, canvas: 'MatplotlibCanvas') -> Figure:
    """
    Copy all axes, artists, and properties from source figure to canvas's figure.
    This avoids the canvas-swap renderer issues.
    """
    dest_fig = canvas.fig
    dest_fig.clear()
    
    # Copy figure-level properties
    dest_fig.set_facecolor(source_fig.get_facecolor())
    dest_fig.set_edgecolor(source_fig.get_edgecolor())
    dest_fig.set_figwidth(source_fig.get_figwidth())
    dest_fig.set_figheight(source_fig.get_figheight())
    dest_fig.set_dpi(source_fig.dpi)
    dest_fig.set_tight_layout(source_fig.get_tight_layout())
    
    # Copy each axes
    for src_ax in source_fig.axes:
        # Create new axes in destination with same position
        dest_ax = dest_fig.add_axes(src_ax.get_position(), 
                                    projection=src_ax.name if hasattr(src_ax, 'name') else None)
        
        # Copy axes properties
        dest_ax.set_facecolor(src_ax.get_facecolor())
        dest_ax.set_xlim(src_ax.get_xlim())
        dest_ax.set_ylim(src_ax.get_ylim())
        dest_ax.set_xscale(src_ax.get_xscale())
        dest_ax.set_yscale(src_ax.get_yscale())
        dest_ax.set_xlabel(src_ax.get_xlabel(), color=src_ax.xaxis.label.get_color())
        dest_ax.set_ylabel(src_ax.get_ylabel(), color=src_ax.yaxis.label.get_color())
        dest_ax.set_title(src_ax.get_title(), color=src_ax.title.get_color())
        
        # Copy ticks
        dest_ax.set_xticks(src_ax.get_xticks())
        dest_ax.set_xticklabels([t.get_text() for t in src_ax.get_xticklabels()])
        dest_ax.set_yticks(src_ax.get_yticks())
        dest_ax.set_yticklabels([t.get_text() for t in src_ax.get_yticklabels()])
        plt.setp(dest_ax.get_xticklabels(), rotation=45, ha='right')
        
        # Copy grid
        grid_on = src_ax.xaxis.get_gridlines() and any(gl.get_visible() for gl in src_ax.xaxis.get_gridlines())
        grid_color = src_ax.xaxis.get_gridlines()[0].get_color() if src_ax.xaxis.get_gridlines() else grid
        dest_ax.grid(grid_on, color=grid_color, linewidth=0.6, alpha=0.5)
        dest_ax.set_axisbelow(True)
        
        # Copy spines
        for spine_name, spine in src_ax.spines.items():
            dest_spine = dest_ax.spines[spine_name]
            dest_spine.set_color(spine.get_edgecolor())
            dest_spine.set_linewidth(spine.get_linewidth())
            dest_spine.set_visible(spine.get_visible())
        
        # Copy tick params
        dest_ax.tick_params(axis='both', colors=src_ax.xaxis.get_ticklabels()[0].get_color() if src_ax.get_xticklabels() else 'black', labelsize=9)
        
        # Copy all artists (lines, patches, collections, etc.)
        for artist in src_ax.get_children():
            if artist == src_ax.patch or artist in src_ax.spines.values():
                continue
            # Lines
            if hasattr(artist, 'get_xdata') and hasattr(artist, 'get_ydata'):
                try:
                    line = dest_ax.plot(artist.get_xdata(), artist.get_ydata(),
                                        color=artist.get_color(),
                                        linestyle=artist.get_linestyle(),
                                        marker=artist.get_marker(),
                                        markersize=artist.get_markersize(),
                                        linewidth=artist.get_linewidth(),
                                        label=artist.get_label())[0]
                    # Copy other properties
                    line.set_alpha(artist.get_alpha())
                    line.set_zorder(artist.get_zorder())
                except Exception:
                    pass
            
            # Patches (bars, rectangles) - don't skip _nolegend_ for patches
            elif hasattr(artist, 'get_facecolor') and hasattr(artist, 'get_xy'):
                try:
                    patch = dest_ax.add_patch(artist.__class__(artist.get_xy(),
                                                               artist.get_width(),
                                                               artist.get_height(),
                                                               facecolor=artist.get_facecolor(),
                                                               edgecolor=artist.get_edgecolor(),
                                                               linewidth=artist.get_linewidth(),
                                                               alpha=artist.get_alpha(),
                                                               zorder=artist.get_zorder()))
                except Exception:
                    pass
            
            # Collections (scatter, barh, etc.)
            elif hasattr(artist, 'get_paths') or hasattr(artist, 'get_offsets'):
                try:
                    # For collections, we can't easily copy, so re-create from data if possible
                    if hasattr(artist, 'get_offsets'):
                        offsets = artist.get_offsets()
                        if len(offsets) > 0:
                            dest_ax.scatter(offsets[:, 0], offsets[:, 1],
                                            c=artist.get_facecolor(),
                                            edgecolors=artist.get_edgecolor(),
                                            s=artist.get_sizes(),
                                            alpha=artist.get_alpha(),
                                            label=artist.get_label())
                except Exception:
                    pass
        
        # Copy legend
        legend = src_ax.get_legend()
        if legend:
            handles, labels = src_ax.get_legend_handles_labels()
            if handles:
                # Get legend location
                loc = getattr(legend, '_loc', 'best')
                dest_legend = dest_ax.legend(handles, labels, loc=loc)
                dest_legend.get_frame().set_facecolor(src_ax.get_facecolor())
                dest_legend.get_frame().set_edgecolor(TOKENS["border"])
                for txt in dest_legend.get_texts():
                    txt.set_color(TOKENS["text"])
    
    # Copy suptitle
    if source_fig._suptitle:
        dest_fig.suptitle(source_fig._suptitle.get_text())
    
    dest_fig.set_tight_layout(source_fig.get_tight_layout())
    dest_fig.canvas.draw_idle()
    return dest_fig


class MatplotlibCanvas(FigureCanvas):
    """Matplotlib canvas embedded in Qt widget."""
    
    def __init__(self, parent=None, figsize=(10, 5), dpi=100):
        self.fig = Figure(figsize=figsize, dpi=dpi, tight_layout=True)
        super().__init__(self.fig)
        self.setParent(parent)
        
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.updateGeometry()
    
    def update_figure(self, new_fig: Figure):
        """Replace current figure with new one by copying content (avoids canvas-swap renderer issues)."""
        # Close the old figure to free resources
        import matplotlib.pyplot as plt
        plt.close(self.fig)
        
        # Create new figure for canvas
        self.fig = Figure(figsize=new_fig.get_size_inches(), dpi=new_fig.dpi, tight_layout=new_fig.get_tight_layout())
        self.fig.set_canvas(self)
        
        # Copy content from source figure to canvas figure
        copy_figure_to_canvas(new_fig, self)
        
        # Close source figure
        plt.close(new_fig)
        
        # Ensure canvas is realized before drawing
        self._ensure_realized()
        
        # Redraw
        self.draw()
    
    def _ensure_realized(self):
        """Ensure the canvas has a valid winId for proper rendering."""
        try:
            if not self.winId():
                self.create()
        except Exception:
            pass
    
    def clear(self):
        """Clear the current figure."""
        import matplotlib.pyplot as plt
        plt.close(self.fig)
        self.fig = Figure(figsize=self.fig.get_size_inches(), dpi=self.fig.dpi, tight_layout=True)
        self.fig.set_canvas(self)
        self.draw()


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
        
        # Empty/error state overlay
        self.empty_label = QLabel("")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setWordWrap(True)
        self.empty_label.setStyleSheet(f"color: {TOKENS['text_muted']}; font-size: 12px; padding: 20px;")
        self.empty_label.hide()
        self.layout.addWidget(self.empty_label)
    
    def update_chart(self, fig: Figure):
        """Update the displayed chart with theme applied."""
        if fig is None or len(fig.axes) == 0:
            self._show_empty("Not enough data for this chart")
            return
        
        self._hide_empty()
        self.canvas.update_figure(fig)
        
        # Force repaint to ensure the chart is visible
        self.canvas.repaint()
        self.repaint()
    
    def _show_empty(self, message: str):
        """Show empty state message."""
        self.canvas.fig.clear()
        # Apply theme to empty figure
        from gui.theme import TOKENS
        empty_ax = self.canvas.fig.add_subplot(111)
        empty_ax.set_facecolor(TOKENS["surface"])
        empty_ax.set_xticks([])
        empty_ax.set_yticks([])
        for spine in empty_ax.spines.values():
            spine.set_visible(False)
        self.canvas.draw()
        self.empty_label.setText(message)
        self.empty_label.show()
    
    def _hide_empty(self):
        """Hide empty state message."""
        self.empty_label.hide()
    
    def clear(self):
        """Clear the chart."""
        self.canvas.fig.clear()
        self.canvas.draw()
        self._hide_empty()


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