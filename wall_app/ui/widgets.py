"""Reusable native PySide6 widgets for SlipSurfaceIQ Wall."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, __version__
from .theme import module_icon, symbol_icon

HAS_DXF = True


def say(lang: str, en: str, tr: str) -> str:
    return tr if lang == "tr" else en


def parse_number(text: str) -> float:
    """Parse a user-typed decimal number, accepting Turkish decimal commas."""
    cleaned = text.strip().replace("\u00a0", "").replace(" ", "")
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    else:
        cleaned = cleaned.replace(",", ".")
    return float(cleaned)


class MetricCard(QFrame):
    """KPI summary card with semantic check-state accent bar."""

    def __init__(self, title: str = "", value: str = "—", sub: str = "", state: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("settleMetricCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(82)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(2)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("settleMetricTitle")
        self.title_label.setWordWrap(True)

        self.value_label = QLabel(value)
        self.value_label.setObjectName("settleMetricValue")

        self.sub_label = QLabel(sub)
        self.sub_label.setObjectName("settleMetricSub")
        self.sub_label.setWordWrap(True)

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.sub_label)
        layout.addStretch(1)

        self.set_data(title, value, sub, state)

    def set_data(self, title: str, value: str, sub: str = "", state: str = "") -> None:
        self.title_label.setText(title)
        self.value_label.setText(value)
        self.sub_label.setText(sub)
        self.sub_label.setVisible(bool(sub))
        self.setProperty("checkState", state)
        self.value_label.setProperty("checkState", state)
        for widget in (self, self.value_label):
            widget.style().unpolish(widget)
            widget.style().polish(widget)


class WarningBanner(QFrame):
    """Auto-hiding Nordic Dark amber banner for engineering warnings."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("settleWarningBanner")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)

        self.heading = QLabel()
        self.heading.setStyleSheet("font-weight: 700; color: #EBCB8B;")
        self.body = QLabel()
        self.body.setWordWrap(True)
        layout.addWidget(self.heading)
        layout.addWidget(self.body)
        self.setVisible(False)

    def set_warnings(self, warnings: list[str], lang: str = "tr") -> None:
        if not warnings:
            self.setVisible(False)
            return
        self.heading.setText(
            say(lang, f"Warnings ({len(warnings)})", f"Uyarılar ({len(warnings)})")
        )
        self.body.setText("\n".join(f"• {w}" for w in warnings))
        self.setVisible(True)


class NumericField(QWidget):
    """Double spinbox paired with an optional unit label."""

    valueChanged = Signal(float)

    def __init__(
        self,
        minimum: float = -1e9,
        maximum: float = 1e9,
        decimals: int = 2,
        step: float = 0.1,
        unit: str = "",
        parent=None,
    ):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.spin = QDoubleSpinBox()
        self.spin.setDecimals(decimals)
        self.spin.setRange(minimum, maximum)
        self.spin.setSingleStep(step)
        self.spin.setKeyboardTracking(False)
        self.spin.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.spin.valueChanged.connect(self.valueChanged.emit)
        layout.addWidget(self.spin, 1)

        self.unit_label = QLabel(unit)
        self.unit_label.setObjectName("settleFieldUnit")
        self.unit_label.setVisible(bool(unit))
        layout.addWidget(self.unit_label)

    def value(self) -> float:
        return float(self.spin.value())

    def setValue(self, val: float) -> None:
        self.spin.setValue(float(val))


class DataTable(QWidget):
    """Native typed input table with add, duplicate, reorder up/down, and remove."""

    changed = Signal()

    def __init__(self, spec: dict, rows: list, lang: str = "tr", parent=None):
        super().__init__(parent)
        self.columns = list(spec.get("columns", []))
        self.lang = lang
        self._building = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        self.btn_add = QPushButton(say(lang, "+ Row", "+ Satır"))
        self.btn_dup = QPushButton(say(lang, "Duplicate", "Çoğalt"))
        self.btn_up = QPushButton("↑")
        self.btn_up.setFixedWidth(34)
        self.btn_down = QPushButton("↓")
        self.btn_down.setFixedWidth(34)
        self.btn_del = QPushButton(say(lang, "Remove", "Sil"))
        self.btn_del.setObjectName("settleDangerBtn")

        self.btn_add.clicked.connect(self.add_row)
        self.btn_dup.clicked.connect(self.duplicate_selected)
        self.btn_up.clicked.connect(lambda: self.move_selected(-1))
        self.btn_down.clicked.connect(lambda: self.move_selected(1))
        self.btn_del.clicked.connect(self.remove_selected)

        for btn in (self.btn_add, self.btn_dup, self.btn_up, self.btn_down, self.btn_del):
            bar.addWidget(btn)
        bar.addStretch(1)
        layout.addLayout(bar)

        self.table = QTableWidget(self)
        self.table.setColumnCount(len(self.columns))
        self.table.setHorizontalHeaderLabels(
            [str(c.get("label", c.get("key", ""))) for c in self.columns]
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(62)
        for i, col in enumerate(self.columns):
            lbl = str(col.get("label", col.get("key", "")))
            width = max(84, min(220, len(lbl) * 7 + 34))
            if col.get("kind") == "select":
                width = max(145, width)
            header.resizeSection(i, width)
            item = self.table.horizontalHeaderItem(i)
            if item is not None:
                item.setToolTip(lbl)

        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setHorizontalScrollMode(QTableWidget.ScrollMode.ScrollPerPixel)
        self.table.setMinimumHeight(230)
        self.table.itemChanged.connect(self._on_item_changed)
        layout.addWidget(self.table, 1)

        note = spec.get("note")
        if note:
            lbl = QLabel(str(note))
            lbl.setObjectName("settleHintLabel")
            lbl.setWordWrap(True)
            layout.addWidget(lbl)

        self.set_rows(rows, emit=False)

    def _on_item_changed(self, _item) -> None:
        if not self._building:
            self.changed.emit()

    def _emit_change(self, *_args) -> None:
        if not self._building:
            self.changed.emit()

    def set_rows(self, rows: list, emit: bool = False) -> None:
        self._building = True
        try:
            self.table.setRowCount(0)
            for row in rows or []:
                if isinstance(row, dict):
                    self._append_row(row)
        finally:
            self._building = False
        if emit:
            self.changed.emit()

    def _append_row(self, row: dict) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c, col in enumerate(self.columns):
            key = col.get("key", "")
            kind = col.get("kind", "text")
            val = row.get(key, "")
            if kind == "select" and col.get("options"):
                combo = QComboBox()
                for opt in col["options"]:
                    combo.addItem(str(opt.get("label", opt.get("value", ""))), opt.get("value"))
                idx = combo.findData(val)
                if idx >= 0:
                    combo.setCurrentIndex(idx)
                elif val is not None and val != "":
                    combo.addItem(str(val), val)
                    combo.setCurrentIndex(combo.count() - 1)
                combo.currentIndexChanged.connect(self._emit_change)
                self.table.setCellWidget(r, c, combo)
            elif kind == "check":
                chk = QCheckBox()
                chk.setChecked(bool(val))
                chk.stateChanged.connect(self._emit_change)
                self.table.setCellWidget(r, c, chk)
            else:
                text = "" if val is None else str(val)
                item = QTableWidgetItem(text)
                if kind == "number":
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(r, c, item)

    def get_rows(self) -> list[dict]:
        rows: list[dict] = []
        for r in range(self.table.rowCount()):
            entry: dict = {}
            for c, col in enumerate(self.columns):
                key = col.get("key", "")
                kind = col.get("kind", "text")
                widget = self.table.cellWidget(r, c)
                if isinstance(widget, QComboBox):
                    entry[key] = widget.currentData()
                elif isinstance(widget, QCheckBox):
                    entry[key] = widget.isChecked()
                else:
                    item = self.table.item(r, c)
                    raw = item.text().strip() if item is not None else ""
                    if kind == "number":
                        if raw == "":
                            entry[key] = None
                        else:
                            try:
                                entry[key] = parse_number(raw)
                            except ValueError:
                                entry[key] = raw
                    else:
                        entry[key] = raw
            rows.append(entry)
        return rows

    def add_row(self) -> None:
        current = self.get_rows()
        template = dict(current[-1]) if current else {}
        self._building = True
        try:
            self._append_row(template)
        finally:
            self._building = False
        self.table.selectRow(self.table.rowCount() - 1)
        self.changed.emit()

    def duplicate_selected(self) -> None:
        rows = self.get_rows()
        if not rows:
            return
        idx = self.table.currentRow()
        if idx < 0 or idx >= len(rows):
            idx = len(rows) - 1
        rows.insert(idx + 1, dict(rows[idx]))
        self.set_rows(rows, emit=True)
        self.table.selectRow(idx + 1)

    def move_selected(self, delta: int) -> None:
        rows = self.get_rows()
        idx = self.table.currentRow()
        target = idx + delta
        if idx < 0 or target < 0 or target >= len(rows):
            return
        rows[idx], rows[target] = rows[target], rows[idx]
        self.set_rows(rows, emit=True)
        self.table.selectRow(target)

    def remove_selected(self) -> None:
        if self.table.rowCount() == 0:
            return
        idx = self.table.currentRow()
        if idx < 0:
            idx = self.table.rowCount() - 1
        self.table.removeRow(idx)
        self.changed.emit()


class HeaderBar(QFrame):
    """Top application bar with brand mark, quick actions, export, and Run CTA."""

    newRequested = Signal()
    openRequested = Signal()
    saveRequested = Signal()
    exportPdfRequested = Signal()
    exportDxfRequested = Signal()
    languageToggled = Signal()
    calculateRequested = Signal()

    def __init__(self, lang: str = "tr", parent=None):
        super().__init__(parent)
        self.setObjectName("settleHeaderBar")
        self.lang = lang

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(10)

        brand_mark = QLabel()
        brand_mark.setFixedSize(26, 32)
        brand_mark.setPixmap(symbol_icon().pixmap(26, 32))
        layout.addWidget(brand_mark)

        icon_badge = QLabel()
        icon_badge.setObjectName("settleIconBadge")
        icon_badge.setFixedSize(36, 36)
        icon_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_badge.setPixmap(module_icon().pixmap(22, 22))
        layout.addWidget(icon_badge)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        title_col.setContentsMargins(0, 0, 0, 0)
        self.title_label = QLabel(APP_NAME)
        self.title_label.setObjectName("settleBrandTitle")
        self.subtitle_label = QLabel()
        self.subtitle_label.setObjectName("settleBrandSubtitle")
        title_col.addWidget(self.title_label)
        title_col.addWidget(self.subtitle_label)
        layout.addLayout(title_col)

        layout.addStretch(1)

        self.btn_new = QPushButton()
        self.btn_open = QPushButton()
        self.btn_save = QPushButton()
        self.btn_pdf = QPushButton("PDF")
        self.btn_pdf.setObjectName("settleSecondaryBtn")
        self.btn_dxf = QPushButton("DXF")
        self.btn_dxf.setObjectName("settleSecondaryBtn")
        self.btn_dxf.setVisible(HAS_DXF)
        self.btn_lang = QPushButton()
        self.btn_lang.setObjectName("settleLangBtn")
        self.btn_calc = QPushButton()
        self.btn_calc.setObjectName("settlePrimaryBtn")

        self.btn_new.clicked.connect(self.newRequested.emit)
        self.btn_open.clicked.connect(self.openRequested.emit)
        self.btn_save.clicked.connect(self.saveRequested.emit)
        self.btn_pdf.clicked.connect(self.exportPdfRequested.emit)
        self.btn_dxf.clicked.connect(self.exportDxfRequested.emit)
        self.btn_lang.clicked.connect(self.languageToggled.emit)
        self.btn_calc.clicked.connect(self.calculateRequested.emit)

        for btn in (
            self.btn_new,
            self.btn_open,
            self.btn_save,
            self.btn_pdf,
            self.btn_dxf,
            self.btn_lang,
            self.btn_calc,
        ):
            layout.addWidget(btn)

        self.retranslate(lang)

    def retranslate(self, lang: str) -> None:
        self.lang = lang
        self.subtitle_label.setText(
            say(
                lang,
                f"Reinforced concrete retaining wall stability, seismic spectrum, rebar design & DXF · v{__version__}",
                f"Betonarme istinat duvarı stabilite, TBDY 2018 deprem, donatı tasarımı ve DXF · v{__version__}",
            )
        )
        self.btn_new.setText(say(lang, "New", "Yeni"))
        self.btn_open.setText(say(lang, "Open", "Aç"))
        self.btn_save.setText(say(lang, "Save", "Kaydet"))
        self.btn_pdf.setToolTip(
            say(lang, "Export PDF calculation report", "PDF hesap raporu dışa aktar")
        )
        self.btn_dxf.setToolTip(
            say(lang, "Export DXF CAD reinforcement drawing", "DXF donatı çizimi dışa aktar")
        )
        self.btn_lang.setText("EN · English" if lang == "tr" else "TR · Türkçe")
        self.btn_calc.setText(say(lang, "Run Analysis", "Hesapla"))
        self.btn_calc.setToolTip(
            say(lang, "Run engineering analysis (F5)", "Mühendislik analizini çalıştır (F5)")
        )
