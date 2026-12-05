"""Right-hand engineering results workspace for SlipSurfaceIQ Wall."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .plot_canvas import InteractivePlotWidget
from .widgets import MetricCard, WarningBanner, say

HAS_STUDY = False
HAS_HEIGHTS = False
HAS_DXF = True

STATE_COLORS = {
    "ok": QColor("#A3BE8C"),
    "bad": QColor("#E6949D"),
    "warn": QColor("#EBCB8B"),
}

TABLE_TITLES = {
    "table": ("Detailed Results", "Detaylı Sonuçlar"),
    "external": ("External Stability Checks", "Dış Stabilite Kontrolleri"),
    "bearing": ("Bearing Capacity", "Taşıma Gücü"),
    "layers": ("Reinforcement Layers", "Donatı Tabakaları"),
    "seismic_layers": ("Seismic Reinforcement Checks", "Sismik Donatı Kontrolleri"),
    "stability": ("Stability Checks", "Stabilite Kontrolleri"),
    "methods": ("Earth Pressure Methods", "Toprak Basıncı Yöntemleri"),
    "forces": ("Force Summary", "Kuvvet Özeti"),
    "seismic": ("Seismic Parameters", "Sismik Parametreler"),
    "design": ("Reinforced Concrete Design", "Betonarme Tasarım"),
    "schedule": ("Reinforcement Bar Schedule", "Donatı Metrajı"),
}


def _build_readonly_table(
    columns: list[str], rows: list, row_states: list | None = None
) -> QTableWidget:
    table = QTableWidget(len(rows), len(columns))
    table.setHorizontalHeaderLabels([str(c) for c in columns])
    table.setAlternatingRowColors(True)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(28)

    for r, row in enumerate(rows):
        if isinstance(row, dict) and "cells" in row:
            cells = row["cells"]
            states = row.get("states") or [""] * len(cells)
        else:
            cells = row
            st = row_states[r] if row_states and r < len(row_states) else ""
            states = [st] * len(cells)
        for c, val in enumerate(cells):
            if c >= len(columns):
                break
            item = QTableWidgetItem("" if val is None else str(val))
            state = states[c] if c < len(states) else ""
            if state in STATE_COLORS:
                item.setForeground(STATE_COLORS[state])
            if c > 0 and isinstance(val, str) and any(ch.isdigit() for ch in val):
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(r, c, item)

    table.resizeColumnsToContents()
    hdr = table.horizontalHeader()
    hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    hdr.setStretchLastSection(True)
    for c in range(len(columns)):
        hdr.resizeSection(c, max(76, hdr.sectionSize(c) + 18))
    visible_rows = min(max(len(rows), 2), 10)
    table.setMinimumHeight(34 + visible_rows * 30)
    return table


class ResultsPanel(QWidget):
    """Summary KPI cards & tables, interactive Matplotlib plots, study runner, and report."""

    analysisFigureRequested = Signal(str)
    studyFigureRequested = Signal(str, str)
    studyRunRequested = Signal()
    studyCancelRequested = Signal()
    exportCsvRequested = Signal()
    exportXlsxRequested = Signal()
    exportPdfRequested = Signal()
    exportHtmlRequested = Signal()
    exportDocxRequested = Signal()
    exportDxfRequested = Signal()

    def __init__(self, lang: str = "tr", parent=None):
        super().__init__(parent)
        self.lang = lang
        self._last_result: dict | None = None
        self._figure_labels: dict[str, str] = {}
        self._study_view_labels: dict[str, str] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)

        self._build_summary_tab()
        self._build_charts_tab()
        if HAS_STUDY or HAS_HEIGHTS:
            self._build_study_tab()
        self._build_report_tab()

        self.retranslate(lang)

    # ------------------------------------------------------------------ Tab 1: Summary
    def _build_summary_tab(self) -> None:
        container = QWidget()
        self.summary_vbox = QVBoxLayout(container)
        self.summary_vbox.setContentsMargins(10, 10, 10, 10)
        self.summary_vbox.setSpacing(10)

        self.warning_banner = WarningBanner()
        self.summary_vbox.addWidget(self.warning_banner)

        self.kpi_container = QWidget()
        self.kpi_grid = QGridLayout(self.kpi_container)
        self.kpi_grid.setContentsMargins(0, 0, 0, 0)
        self.kpi_grid.setSpacing(8)
        self.summary_vbox.addWidget(self.kpi_container)

        self.headline_strip = QFrame()
        self.headline_strip.setObjectName("settleInfoStrip")
        hl_layout = QHBoxLayout(self.headline_strip)
        hl_layout.setContentsMargins(12, 8, 12, 8)
        self.lbl_headline = QLabel("—")
        self.lbl_headline.setWordWrap(True)
        hl_layout.addWidget(self.lbl_headline)
        self.summary_vbox.addWidget(self.headline_strip)

        self.tables_host = QWidget()
        self.tables_layout = QVBoxLayout(self.tables_host)
        self.tables_layout.setContentsMargins(0, 0, 0, 0)
        self.tables_layout.setSpacing(10)
        self.summary_vbox.addWidget(self.tables_host)
        self.summary_vbox.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(container)
        self.tabs.addTab(scroll, "")

    # ------------------------------------------------------------------ Tab 2: Charts
    def _build_charts_tab(self) -> None:
        self.analysis_plot = InteractivePlotWidget(self.lang, self)
        self.analysis_plot.viewSelected.connect(self.analysisFigureRequested.emit)
        self.tabs.addTab(self.analysis_plot, "")

    # ------------------------------------------------------------------ Tab 3: Study / Heights
    def _build_study_tab(self) -> None:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(8)

        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)
        self.btn_study_run = QPushButton()
        self.btn_study_run.setObjectName("settlePrimaryBtn")
        self.btn_study_cancel = QPushButton()
        self.btn_study_cancel.setObjectName("settleDangerBtn")
        self.btn_study_cancel.setEnabled(False)
        self.study_progress = QProgressBar()
        self.study_progress.setRange(0, 100)
        self.study_progress.setValue(0)
        self.btn_export_csv = QPushButton()
        self.btn_export_csv.setEnabled(False)
        self.btn_export_xlsx = QPushButton()
        self.btn_export_xlsx.setEnabled(False)

        self.btn_study_run.clicked.connect(self.studyRunRequested.emit)
        self.btn_study_cancel.clicked.connect(self.studyCancelRequested.emit)
        self.btn_export_csv.clicked.connect(self.exportCsvRequested.emit)
        self.btn_export_xlsx.clicked.connect(self.exportXlsxRequested.emit)

        ctrl.addWidget(self.btn_study_run)
        ctrl.addWidget(self.btn_study_cancel)
        ctrl.addWidget(self.study_progress, 1)
        ctrl.addWidget(self.btn_export_csv)
        ctrl.addWidget(self.btn_export_xlsx)
        vbox.addLayout(ctrl)

        self.lbl_study_status = QLabel()
        self.lbl_study_status.setObjectName("settleHintLabel")
        vbox.addWidget(self.lbl_study_status)

        self.study_subtabs = QTabWidget()

        plot_tab = QWidget()
        pt_layout = QVBoxLayout(plot_tab)
        pt_layout.setContentsMargins(6, 6, 6, 6)
        pt_layout.setSpacing(6)
        self.out_row_widget = QWidget()
        out_row = QHBoxLayout(self.out_row_widget)
        out_row.setContentsMargins(0, 0, 0, 0)
        self.lbl_study_output = QLabel()
        self.cb_study_output = QComboBox()
        self.cb_study_output.setMinimumWidth(220)
        self.cb_study_output.currentIndexChanged.connect(self._emit_study_figure)
        out_row.addWidget(self.lbl_study_output)
        out_row.addWidget(self.cb_study_output)
        out_row.addStretch(1)
        self.out_row_widget.setVisible(HAS_STUDY)
        pt_layout.addWidget(self.out_row_widget)

        self.study_plot = InteractivePlotWidget(self.lang, self)
        self.study_plot.viewSelected.connect(lambda _k: self._emit_study_figure())
        pt_layout.addWidget(self.study_plot, 1)
        self.study_subtabs.addTab(plot_tab, "")

        self.study_summary_text = QPlainTextEdit()
        self.study_summary_text.setObjectName("settleReportText")
        self.study_summary_text.setReadOnly(True)
        self.study_subtabs.addTab(self.study_summary_text, "")

        self.study_table = QTableWidget()
        self.study_table.setAlternatingRowColors(True)
        self.study_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.study_table.verticalHeader().setVisible(False)
        self.study_subtabs.addTab(self.study_table, "")

        vbox.addWidget(self.study_subtabs, 1)
        self.tabs.addTab(page, "")

    # ------------------------------------------------------------------ Tab 4: Report
    def _build_report_tab(self) -> None:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(8)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.lbl_export_title = QLabel()
        self.lbl_export_title.setObjectName("settleSectionHeading")
        self.btn_rep_pdf = QPushButton("PDF")
        self.btn_rep_pdf.setObjectName("settlePrimaryBtn")
        self.btn_rep_html = QPushButton("HTML")
        self.btn_rep_html.setObjectName("settleSecondaryBtn")
        self.btn_rep_docx = QPushButton("DOCX")
        self.btn_rep_docx.setObjectName("settleSecondaryBtn")
        self.btn_rep_dxf = QPushButton("DXF")
        self.btn_rep_dxf.setObjectName("settleSecondaryBtn")
        self.btn_rep_dxf.setVisible(HAS_DXF)

        self.btn_rep_pdf.clicked.connect(self.exportPdfRequested.emit)
        self.btn_rep_html.clicked.connect(self.exportHtmlRequested.emit)
        self.btn_rep_docx.clicked.connect(self.exportDocxRequested.emit)
        self.btn_rep_dxf.clicked.connect(self.exportDxfRequested.emit)

        bar.addWidget(self.lbl_export_title)
        bar.addStretch(1)
        bar.addWidget(self.btn_rep_pdf)
        bar.addWidget(self.btn_rep_html)
        bar.addWidget(self.btn_rep_docx)
        bar.addWidget(self.btn_rep_dxf)
        vbox.addLayout(bar)

        self.report_text = QPlainTextEdit()
        self.report_text.setObjectName("settleReportText")
        self.report_text.setReadOnly(True)
        vbox.addWidget(self.report_text, 1)

        self.tabs.addTab(page, "")

    def _emit_study_figure(self, *_args) -> None:
        if not (HAS_STUDY or HAS_HEIGHTS):
            return
        view = self.study_plot.current_view()
        if not view:
            return
        output = str(self.cb_study_output.currentData() or "") if HAS_STUDY else ""
        self.studyFigureRequested.emit(view, output)

    # ------------------------------------------------------------------ Retranslate & Meta
    def update_meta(self, meta: dict, lang: str) -> None:
        self.lang = lang
        self._figure_labels = dict(meta.get("figure_labels") or {})
        self._study_view_labels = dict(
            meta.get("study_view_labels") or meta.get("height_view_labels") or {}
        )
        self.retranslate(lang)

    def retranslate(self, lang: str) -> None:
        self.lang = lang
        self.tabs.setTabText(0, say(lang, "Summary", "Özet"))
        self.tabs.setTabText(1, say(lang, "Charts", "Grafikler"))
        if HAS_STUDY or HAS_HEIGHTS:
            study_tab_title = (
                say(lang, "Height Study", "Yükseklik Çalışması")
                if HAS_HEIGHTS
                else say(lang, "Study Results", "Parametrik Çalışma")
            )
            self.tabs.setTabText(2, study_tab_title)
            self.tabs.setTabText(3, say(lang, "Calculation Report", "Hesap Raporu"))
            self.btn_study_run.setText(
                say(lang, "Run Height Study", "Çalışmayı Başlat")
                if HAS_HEIGHTS
                else say(lang, "Run Study", "Çalışmayı Başlat")
            )
            self.btn_study_cancel.setText(say(lang, "Cancel", "İptal"))
            self.btn_export_csv.setText(say(lang, "Export CSV", "CSV Dışa Aktar"))
            self.btn_export_xlsx.setText(say(lang, "Export XLSX", "XLSX Dışa Aktar"))
            self.lbl_study_output.setText(say(lang, "Output quantity:", "Çıktı büyüklüğü:"))
            self.study_subtabs.setTabText(0, say(lang, "Plots", "Grafikler"))
            self.study_subtabs.setTabText(
                1, say(lang, "Summary / Statistics", "Özet / İstatistik")
            )
            self.study_subtabs.setTabText(2, say(lang, "Data Table", "Veri Tablosu"))
            self.study_plot.retranslate(lang)
            if not self.btn_export_csv.isEnabled():
                no_data = say(lang, "No study results yet.", "Henüz çalışma sonucu yok.")
                self.lbl_study_status.setText(no_data)
        else:
            self.tabs.setTabText(2, say(lang, "Calculation Report", "Hesap Raporu"))

        self.analysis_plot.retranslate(lang)
        self.lbl_export_title.setText(
            say(lang, "Export full calculation report:", "Tam hesap raporunu dışa aktar:")
        )

    # ------------------------------------------------------------------ Populate Results
    def set_result(self, res: dict) -> None:
        self._last_result = res
        self.warning_banner.set_warnings(list(res.get("warnings") or []), self.lang)
        self.lbl_headline.setText(str(res.get("headline") or "—"))
        self.report_text.setPlainText(str(res.get("text") or ""))

        # Rebuild KPI cards
        while self.kpi_grid.count():
            item = self.kpi_grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        cards = list(res.get("cards") or [])
        cols = 4 if len(cards) >= 4 else max(1, len(cards))
        for idx, data in enumerate(cards):
            card = MetricCard(
                str(data.get("title", "")),
                str(data.get("value", "—")),
                str(data.get("sub", "")),
                str(data.get("state", "")),
            )
            self.kpi_grid.addWidget(card, idx // cols, idx % cols)

        # Rebuild structured tables
        while self.tables_layout.count():
            item = self.tables_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()

        def _add_table_panel(title: str, tdict: dict) -> None:
            columns = tdict.get("columns") or []
            rows = tdict.get("rows") or []
            if not columns or not rows:
                return
            panel = QFrame()
            panel.setObjectName("settleSectionPanel")
            pl = QVBoxLayout(panel)
            pl.setContentsMargins(10, 8, 10, 10)
            pl.setSpacing(6)
            lbl = QLabel(title)
            lbl.setObjectName("settleSectionHeading")
            pl.addWidget(lbl)
            pl.addWidget(_build_readonly_table(columns, rows, tdict.get("states")))
            self.tables_layout.addWidget(panel)

        if isinstance(res.get("tables"), list):
            for idx, tbl in enumerate(res["tables"]):
                if isinstance(tbl, dict):
                    _add_table_panel(str(tbl.get("title") or f"Table {idx + 1}"), tbl)
        for key, (en_t, tr_t) in TABLE_TITLES.items():
            val = res.get(key)
            if isinstance(val, dict) and "columns" in val and "rows" in val:
                _add_table_panel(say(self.lang, en_t, tr_t), val)

        # Update figure pills
        figs = list(res.get("figures") or [])
        views = [(k, self._figure_labels.get(k, k)) for k in figs]
        active = self.analysis_plot.current_view()
        self.analysis_plot.set_views(views, active_key=active if active in figs else None)
        if views:
            self.analysisFigureRequested.emit(self.analysis_plot.current_view())

    # ------------------------------------------------------------------ Study / Heights UI
    def set_study_running(self, running: bool, status_text: str = "") -> None:
        if not (HAS_STUDY or HAS_HEIGHTS):
            return
        self.btn_study_run.setEnabled(not running)
        self.btn_study_cancel.setEnabled(running)
        if running:
            self.study_progress.setRange(0, 100)
            self.study_progress.setValue(0)
            self.btn_export_csv.setEnabled(False)
            self.btn_export_xlsx.setEnabled(False)
        if status_text:
            self.lbl_study_status.setText(status_text)

    def set_study_progress(self, done: int, total: int) -> None:
        if not (HAS_STUDY or HAS_HEIGHTS):
            return
        if total > 0:
            self.study_progress.setRange(0, total)
            self.study_progress.setValue(done)
        self.lbl_study_status.setText(f"{done} / {total}")

    def clear_study(self) -> None:
        if not (HAS_STUDY or HAS_HEIGHTS):
            return
        no_data = say(self.lang, "No study results yet.", "Henüz çalışma sonucu yok.")
        self.study_progress.setValue(0)
        self.btn_export_csv.setEnabled(False)
        self.btn_export_xlsx.setEnabled(False)
        self.lbl_study_status.setText(no_data)
        self.study_summary_text.clear()
        self.study_table.setRowCount(0)
        self.study_table.setColumnCount(0)
        self.study_plot.set_views([])
        self.study_plot.clear_plot(no_data)

    def set_study_payload(self, payload: dict, note: str = "") -> None:
        if not (HAS_STUDY or HAS_HEIGHTS):
            return
        if not payload or not payload.get("ok"):
            self.clear_study()
            return
        self.btn_export_csv.setEnabled(True)
        self.btn_export_xlsx.setEnabled(True)
        self.study_progress.setRange(0, 100)
        self.study_progress.setValue(100)
        self.lbl_study_status.setText(note or say(self.lang, "Completed.", "Tamamlandı."))
        self.study_summary_text.setPlainText(str(payload.get("text") or ""))

        if HAS_STUDY:
            outputs = payload.get("outputs") or []
            prev = self.cb_study_output.currentData()
            self.cb_study_output.blockSignals(True)
            self.cb_study_output.clear()
            for item in outputs:
                self.cb_study_output.addItem(str(item["label"]), item["value"])
            idx = self.cb_study_output.findData(prev)
            self.cb_study_output.setCurrentIndex(idx if idx >= 0 else 0)
            self.cb_study_output.blockSignals(False)

        views = list(payload.get("views") or [])
        labeled = [(v, self._study_view_labels.get(v, v)) for v in views]
        prev_v = self.study_plot.current_view()
        self.study_plot.set_views(labeled, active_key=prev_v if prev_v in views else None)
        self._emit_study_figure()

        tbl = payload.get("table") or {}
        cols = tbl.get("columns") or []
        rows = tbl.get("rows") or []
        self.study_table.setColumnCount(len(cols))
        self.study_table.setHorizontalHeaderLabels([str(c) for c in cols])
        self.study_table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            cells = row["cells"] if isinstance(row, dict) and "cells" in row else row
            for c, val in enumerate(cells):
                if c >= len(cols):
                    break
                item = QTableWidgetItem("" if val is None else str(val))
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.study_table.setItem(r, c, item)
        self.study_table.resizeColumnsToContents()
