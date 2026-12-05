"""Interactive Matplotlib canvas widget for SlipSurfaceIQ desktop apps.

Embeds `FigureCanvasQTAgg` directly inside PySide6 with a custom Nordic Dark
toolbar wired to Matplotlib's NavigationToolbar2QT (Reset, Back, Forward, Pan,
Zoom, Save PNG), wrapping pill selectors, and live cursor coordinates.
"""
from __future__ import annotations

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .widgets import say


class InteractivePlotWidget(QWidget):
    """Nordic Dark Matplotlib canvas with wrapping pill selectors and zoom/pan bar."""

    viewSelected = Signal(str)

    def __init__(self, lang: str = "tr", parent=None):
        super().__init__(parent)
        self.lang = lang
        self._current_key = ""
        self._pill_buttons: dict[str, QPushButton] = {}
        self._mpl_cid = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        # Wrapping view selector pills
        self.pill_grid = QGridLayout()
        self.pill_grid.setContentsMargins(0, 0, 0, 0)
        self.pill_grid.setHorizontalSpacing(6)
        self.pill_grid.setVerticalSpacing(5)
        self.pill_group = QButtonGroup(self)
        self.pill_group.setExclusive(True)
        self.pill_container = QWidget()
        self.pill_container.setLayout(self.pill_grid)
        layout.addWidget(self.pill_container)

        # Navigation bar
        nav_frame = QFrame()
        nav_frame.setObjectName("settlePlotToolbar")
        nav_layout = QHBoxLayout(nav_frame)
        nav_layout.setContentsMargins(8, 5, 8, 5)
        nav_layout.setSpacing(6)

        self.btn_home = self._tool_btn()
        self.btn_back = self._tool_btn("←")
        self.btn_fwd = self._tool_btn("→")
        self.btn_pan = self._tool_btn(checkable=True)
        self.btn_zoom = self._tool_btn(checkable=True)
        self.btn_save = self._tool_btn()

        self.coord_label = QLabel("")
        self.coord_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        for btn in (
            self.btn_home,
            self.btn_back,
            self.btn_fwd,
            self.btn_pan,
            self.btn_zoom,
            self.btn_save,
        ):
            nav_layout.addWidget(btn)
        nav_layout.addStretch(1)
        nav_layout.addWidget(self.coord_label)
        layout.addWidget(nav_frame)

        # Canvas host container
        self._canvas_host = QWidget()
        self._canvas_layout = QVBoxLayout(self._canvas_host)
        self._canvas_layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._canvas_host, 1)

        self.figure: Figure | None = None
        self.canvas: FigureCanvasQTAgg | None = None
        self._mpl_toolbar: NavigationToolbar2QT | None = None

        self.btn_home.clicked.connect(self._on_home)
        self.btn_back.clicked.connect(self._on_back)
        self.btn_fwd.clicked.connect(self._on_fwd)
        self.btn_pan.clicked.connect(self._toggle_pan)
        self.btn_zoom.clicked.connect(self._toggle_zoom)
        self.btn_save.clicked.connect(self.save_png)

        self.clear_plot()
        self.retranslate(lang)

    def _tool_btn(self, text: str = "", checkable: bool = False) -> QPushButton:
        btn = QPushButton(text)
        btn.setObjectName("settlePlotToolBtn")
        btn.setCheckable(checkable)
        return btn

    def _on_home(self) -> None:
        if self._mpl_toolbar is not None:
            self._mpl_toolbar.home()

    def _on_back(self) -> None:
        if self._mpl_toolbar is not None:
            self._mpl_toolbar.back()

    def _on_fwd(self) -> None:
        if self._mpl_toolbar is not None:
            self._mpl_toolbar.forward()

    def _toggle_pan(self) -> None:
        if self._mpl_toolbar is None:
            return
        if self.btn_zoom.isChecked():
            self.btn_zoom.setChecked(False)
        self._mpl_toolbar.pan()

    def _toggle_zoom(self) -> None:
        if self._mpl_toolbar is None:
            return
        if self.btn_pan.isChecked():
            self.btn_pan.setChecked(False)
        self._mpl_toolbar.zoom()

    def _on_mouse_move(self, event) -> None:
        if event.inaxes is not None and event.xdata is not None and event.ydata is not None:
            self.coord_label.setText(f"x = {event.xdata:.2f}   y = {event.ydata:.2f}")
        else:
            self.coord_label.setText("")

    def retranslate(self, lang: str) -> None:
        self.lang = lang
        self.btn_home.setText(say(lang, "Reset", "Sıfırla"))
        self.btn_home.setToolTip(say(lang, "Reset zoom and pan", "Görünümü sıfırla"))
        self.btn_back.setToolTip(say(lang, "Previous view", "Önceki görünüm"))
        self.btn_fwd.setToolTip(say(lang, "Next view", "Sonraki görünüm"))
        self.btn_pan.setText(say(lang, "Pan", "Kaydır"))
        self.btn_zoom.setText(say(lang, "Zoom", "Yakınlaştır"))
        self.btn_save.setText(say(lang, "Save PNG", "PNG Kaydet"))

    def set_views(self, views: list[tuple[str, str]], active_key: str | None = None) -> None:
        for btn in self._pill_buttons.values():
            self.pill_group.removeButton(btn)
            btn.deleteLater()
        self._pill_buttons.clear()
        while self.pill_grid.count():
            item = self.pill_grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()

        max_len = max((len(lbl) for _, lbl in views), default=0)
        per_row = 3 if max_len > 26 else 4
        for idx, (key, label) in enumerate(views):
            btn = QPushButton(label)
            btn.setToolTip(label)
            btn.setObjectName("settlePillBtn")
            btn.setCheckable(True)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.clicked.connect(lambda _checked=False, k=key: self._select_view(k))
            self.pill_group.addButton(btn)
            self.pill_grid.addWidget(btn, idx // per_row, idx % per_row)
            self._pill_buttons[key] = btn

        if views:
            chosen = active_key if active_key in self._pill_buttons else views[0][0]
            self._current_key = chosen
            self._pill_buttons[chosen].setChecked(True)
        else:
            self._current_key = ""

    def current_view(self) -> str:
        return self._current_key

    def _select_view(self, key: str) -> None:
        self._current_key = key
        if key in self._pill_buttons:
            self._pill_buttons[key].setChecked(True)
        self.viewSelected.emit(key)

    def set_figure(self, fig: Figure) -> None:
        """Mount a fresh Matplotlib Figure into the interactive QtAgg canvas."""
        self.btn_pan.setChecked(False)
        self.btn_zoom.setChecked(False)
        self.coord_label.setText("")

        if self._mpl_toolbar is not None:
            self._mpl_toolbar.setParent(None)
            self._mpl_toolbar.deleteLater()
            self._mpl_toolbar = None
        if self.canvas is not None:
            self._canvas_layout.removeWidget(self.canvas)
            self.canvas.setParent(None)
            self.canvas.deleteLater()
            self.canvas = None

        fig.set_dpi(105)
        self.figure = fig
        self.canvas = FigureCanvasQTAgg(fig)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.canvas.setMinimumHeight(320)
        self._canvas_layout.addWidget(self.canvas, 1)

        self._mpl_toolbar = NavigationToolbar2QT(self.canvas, self)
        self._mpl_toolbar.hide()
        self.canvas.mpl_connect("motion_notify_event", self._on_mouse_move)
        self.canvas.draw_idle()

    def clear_plot(self, message: str = "") -> None:
        fig = Figure(figsize=(8.6, 5.8), dpi=105)
        fig.patch.set_facecolor("#2B303B")
        if message:
            ax = fig.add_subplot(111)
            ax.set_facecolor("#303744")
            ax.set_xticks([])
            ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_color("#586676")
            ax.text(
                0.5,
                0.5,
                message,
                color="#C2CCD9",
                ha="center",
                va="center",
                fontsize=11,
                transform=ax.transAxes,
            )
        self.set_figure(fig)

    def save_png(self) -> None:
        if self.figure is None:
            return
        default_name = f"figure_{self._current_key or 'plot'}.png"
        path, _ = QFileDialog.getSaveFileName(
            self,
            say(self.lang, "Save Figure as PNG", "Grafiği PNG Olarak Kaydet"),
            default_name,
            "PNG (*.png)",
        )
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        self.figure.savefig(
            path,
            dpi=180,
            bbox_inches="tight",
            facecolor=self.figure.get_facecolor(),
        )
