"""Schema-driven dynamic PySide6 input workbench for SlipSurfaceIQ Wall."""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .widgets import DataTable, NumericField, parse_number, say

HAS_STUDY = False
HAS_HEIGHTS = False
HAS_GENERATE = False
HAS_SUGGEST = True
HAS_SECTIONS = False
TABLE_KEY_MAP = {}


def _scrollable(widget: QWidget) -> QScrollArea:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setWidget(widget)
    return scroll


def _conditions_match(record: dict, values: dict) -> bool:
    shapes = record.get("shapes")
    if shapes and values.get("shape") not in shapes:
        return False
    when = record.get("when") or []
    if isinstance(when, dict):
        when = [{"key": k, "in": allowed} for k, allowed in when.items()]
    for cond in when:
        if not isinstance(cond, dict):
            continue
        accepted = cond.get("in", [])
        if values.get(cond.get("key")) not in accepted:
            return False
    return True


def _section_label(name: str, lang: str) -> str:
    labels = {
        "project": ("Project", "Proje"),
        "foundation": ("Foundation", "Temel"),
        "site": ("Site / Earthquake", "Saha / Deprem"),
        "intact": ("Intact Rock", "Sağlam Kaya"),
        "mass": ("Rock Mass / GSI", "Kaya Kütlesi / GSI"),
        "structure": ("Structure / Geometry", "Yapı / Geometri"),
        "wall": ("Wall / Geometry", "Duvar / Geometri"),
        "layout": ("Layout", "Yerleşim"),
        "concrete": ("Reinforced Concrete", "Betonarme"),
        "options": ("Options / Criteria", "Analiz / Ölçütler"),
        "soil": ("Soil Profile", "Zemin Profili"),
        "spt": ("SPT Data", "SPT Verileri"),
        "cpt": ("CPT Data", "CPT Verileri"),
        "lab": ("Lab Data", "Lab Verileri"),
        "anchors": ("Anchors / Props", "Ankrajlar"),
        "types": ("Reinforcement Types", "Donatı Tipleri"),
        "layers": ("Reinforcement Layers", "Donatı Tabakaları"),
        "study": ("Parametric Study", "Parametrik Çalışma"),
        "heights": ("Height Study", "Yükseklik Çalışması"),
    }
    pair = labels.get(name)
    if pair is None:
        return name.replace("_", " ").title()
    return pair[1] if lang == "tr" else pair[0]


class StudyVariablesEditor(QWidget):
    """Smart variable picker for parametric and reliability studies."""

    changed = Signal()

    def __init__(self, columns: list[dict], lang: str = "tr", parent=None):
        super().__init__(parent)
        self.lang = lang
        self._columns = columns
        self._choices: list[dict] = []
        self._building = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        self.btn_add = QPushButton(say(lang, "+ Variable", "+ Değişken"))
        self.btn_example = QPushButton(say(lang, "Load Example", "Örnek Değişkenler"))
        self.btn_example.setObjectName("settleSecondaryBtn")
        self.btn_remove = QPushButton(say(lang, "Remove", "Sil"))
        self.btn_remove.setObjectName("settleDangerBtn")

        self.btn_add.clicked.connect(self.add_variable)
        self.btn_example.clicked.connect(self.load_example_variables)
        self.btn_remove.clicked.connect(self.remove_selected)

        bar.addWidget(self.btn_add)
        bar.addWidget(self.btn_example)
        bar.addWidget(self.btn_remove)
        bar.addStretch(1)
        layout.addLayout(bar)

        self.table = QTableWidget(0, len(columns), self)
        self.table.setHorizontalHeaderLabels([c["label"] for c in columns])
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setHorizontalScrollMode(QTableWidget.ScrollMode.ScrollPerPixel)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.setMinimumHeight(200)
        self.table.itemChanged.connect(self._on_item_changed)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        widths = [180, 105, 68, 68, 95, 70, 58, 58]
        for i in range(len(columns)):
            header.resizeSection(i, widths[i] if i < len(widths) else 80)
        layout.addWidget(self.table, 1)

    def set_choices(self, choices: list[dict]) -> None:
        self._choices = list(choices)
        existing = self.get_rows()
        if existing:
            self.set_rows(existing, emit=False)

    def set_rows(self, rows: list[dict], emit: bool = False) -> None:
        self._building = True
        try:
            self.table.setRowCount(0)
            for row in rows or []:
                self._append_row(row)
        finally:
            self._building = False
        if emit:
            self.changed.emit()

    def _append_row(self, row: dict) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c, col in enumerate(self._columns):
            key = col["key"]
            kind = col["kind"]
            val = row.get(key, "")
            if key == "path":
                cb = QComboBox()
                for ch in self._choices:
                    cb.addItem(ch["label"], ch["value"])
                idx = cb.findData(val)
                if idx >= 0:
                    cb.setCurrentIndex(idx)
                elif val:
                    cb.addItem(str(row.get("label") or val), val)
                    cb.setCurrentIndex(cb.count() - 1)
                cb.currentIndexChanged.connect(lambda _i, w=cb: self._on_param_changed(w))
                self.table.setCellWidget(r, c, cb)
            elif kind == "select":
                cb = QComboBox()
                for opt in col.get("options", []):
                    cb.addItem(str(opt["label"]), opt["value"])
                idx = cb.findData(val)
                cb.setCurrentIndex(idx if idx >= 0 else 0)
                if key == "mode":
                    cb.currentIndexChanged.connect(lambda _i, w=cb: self._on_mode_changed(w))
                else:
                    cb.currentIndexChanged.connect(self._emit_change)
                self.table.setCellWidget(r, c, cb)
            else:
                txt = "" if val is None else f"{val:g}" if isinstance(val, (int, float)) else str(val)
                item = QTableWidgetItem(txt)
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(r, c, item)
        self._style_row(r)

    def _row_of(self, widget: QWidget) -> int:
        for r in range(self.table.rowCount()):
            for c in range(self.table.columnCount()):
                if self.table.cellWidget(r, c) is widget:
                    return r
        return -1

    def _col_of(self, key: str) -> int:
        for i, col in enumerate(self._columns):
            if col["key"] == key:
                return i
        return -1

    def _on_param_changed(self, combo: QComboBox) -> None:
        if self._building:
            return
        r = self._row_of(combo)
        if r < 0:
            return
        path = combo.currentData()
        base = next((ch["base"] for ch in self._choices if ch["value"] == path), None)
        if base is not None and base != 0:
            self._building = True
            try:
                for key, mult in (("min", 0.8), ("max", 1.2), ("mean", 1.0)):
                    c = self._col_of(key)
                    if c >= 0:
                        item = self.table.item(r, c)
                        if item is not None:
                            item.setText(f"{round(base * mult, 4):g}")
                self._style_row(r)
            finally:
                self._building = False
        self.changed.emit()

    def _on_mode_changed(self, combo: QComboBox) -> None:
        if self._building:
            return
        r = self._row_of(combo)
        if r >= 0:
            self._building = True
            try:
                self._style_row(r)
            finally:
                self._building = False
        self.changed.emit()

    def _style_row(self, r: int) -> None:
        mode_col = self._col_of("mode")
        cb_mode = self.table.cellWidget(r, mode_col) if mode_col >= 0 else None
        is_range = isinstance(cb_mode, QComboBox) and cb_mode.currentData() == "range"
        dim_fg = QBrush(QColor("#6E7B8C"))
        normal_fg = QBrush(QColor("#EDF1F7"))
        dim_bg = QBrush(QColor("#272D38"))
        active_bg = QBrush(QColor("#2F3B47"))

        for key, active in (
            ("min", is_range),
            ("max", is_range),
            ("n_points", is_range),
            ("mean", not is_range),
            ("cov", not is_range),
        ):
            c = self._col_of(key)
            if c < 0:
                continue
            item = self.table.item(r, c)
            if item is None:
                continue
            if active:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
                item.setForeground(normal_fg)
                item.setBackground(active_bg)
            else:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setForeground(dim_fg)
                item.setBackground(dim_bg)
        dist_col = self._col_of("dist")
        if dist_col >= 0:
            w = self.table.cellWidget(r, dist_col)
            if w is not None:
                w.setEnabled(not is_range)

    def _on_item_changed(self, _item) -> None:
        if not self._building:
            self.changed.emit()

    def _emit_change(self, *_args) -> None:
        if not self._building:
            self.changed.emit()

    def add_variable(self) -> None:
        used = {row.get("path") for row in self.get_rows()}
        chosen = next((ch for ch in self._choices if ch["value"] not in used), None)
        if chosen is None and self._choices:
            chosen = self._choices[0]
        base = float(chosen["base"]) if chosen and chosen.get("base") is not None else 10.0
        lo, hi = (round(base * 0.8, 4), round(base * 1.2, 4)) if base > 0 else (0.1, 1.0)
        spec = {
            "path": chosen["value"] if chosen else "",
            "label": chosen["label"] if chosen else "",
            "mode": "dist",
            "min": lo,
            "max": hi,
            "dist": "normal",
            "mean": round(base, 4),
            "cov": 0.15,
            "n_points": 5,
        }
        self._building = True
        try:
            self._append_row(spec)
        finally:
            self._building = False
        self.changed.emit()

    def load_example_variables(self) -> None:
        picks = [ch for ch in self._choices if ch.get("base") and float(ch["base"]) > 0][:2]
        rows = []
        for idx, ch in enumerate(picks):
            base = float(ch["base"])
            rows.append(
                {
                    "path": ch["value"],
                    "label": ch["label"],
                    "mode": "dist",
                    "min": round(base * 0.8, 4),
                    "max": round(base * 1.2, 4),
                    "dist": "normal" if idx == 0 else "lognormal",
                    "mean": round(base, 4),
                    "cov": 0.12 if idx == 0 else 0.18,
                    "n_points": 5,
                }
            )
        if rows:
            self.set_rows(rows, emit=True)

    def remove_selected(self) -> None:
        if self.table.rowCount() == 0:
            return
        idx = self.table.currentRow()
        if idx < 0:
            idx = self.table.rowCount() - 1
        self.table.removeRow(idx)
        self.changed.emit()

    def get_rows(self) -> list[dict]:
        rows: list[dict] = []
        for r in range(self.table.rowCount()):
            entry: dict = {}
            for c, col in enumerate(self._columns):
                key = col["key"]
                w = self.table.cellWidget(r, c)
                if isinstance(w, QComboBox):
                    entry[key] = w.currentData()
                    if key == "path":
                        entry["label"] = w.currentText()
                else:
                    item = self.table.item(r, c)
                    raw = item.text().strip() if item else ""
                    if raw == "":
                        entry[key] = 5 if key == "n_points" else 0.0
                    else:
                        try:
                            num = parse_number(raw)
                            entry[key] = int(max(2, round(num))) if key == "n_points" else num
                        except ValueError:
                            entry[key] = 5 if key == "n_points" else 0.0
            rows.append(entry)
        return rows


class InputPanel(QWidget):
    """Left workbench built dynamically from the module's bilingual schema."""

    inputsChanged = Signal()
    studyRunRequested = Signal()
    generateRequested = Signal()
    suggestRequested = Signal()

    def __init__(self, lang: str = "tr", parent=None):
        super().__init__(parent)
        self.lang = lang
        self._syncing = False
        self._schema: dict = {}
        self._defaults: dict = {}
        self._values: dict = {}
        self._field_widgets: dict[str, tuple[str, QWidget]] = {}
        self._field_rows: list[tuple[dict, QLabel | None, QWidget]] = []
        self._group_boxes: list[tuple[dict, QGroupBox]] = []
        self._tables: dict[str, DataTable] = {}
        self.study_vars_editor: StudyVariablesEditor | None = None
        self.btn_run_study: QPushButton | None = None
        self._sections_catalog: dict = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)

    def build_from_meta(self, meta: dict, values: dict | None = None, lang: str = "tr") -> None:
        """Build or rebuild all form tabs from `session.meta()` while keeping values."""
        current_tab = self.tabs.currentIndex()
        saved = copy.deepcopy(values) if values is not None else self.get_values()
        self.lang = lang
        self._schema = meta.get("schema", {})
        self._defaults = copy.deepcopy(meta.get("defaults", {}))
        self._sections_catalog = self._schema.get("sections", {}) if HAS_SECTIONS else {}
        merged = {**self._defaults, **saved}

        self._syncing = True
        try:
            self.tabs.clear()
            self._field_widgets.clear()
            self._field_rows.clear()
            self._group_boxes.clear()
            self._tables.clear()
            self.study_vars_editor = None
            self.btn_run_study = None

            study_vars_spec = self._schema.get("study_vars")
            for name, spec in self._schema.items():
                if name in ("study_vars", "sections") or not isinstance(spec, dict):
                    continue
                if "groups" in spec:
                    self._add_groups_tab(
                        name, spec, merged, study_vars_spec if name == "study" else None
                    )
                elif "columns" in spec:
                    data_key = TABLE_KEY_MAP.get(name, name)
                    rows = merged.get(data_key)
                    if rows is None:
                        rows = spec.get("rows", [])
                    tbl = DataTable(spec, rows, lang=lang, parent=self)
                    tbl.changed.connect(self._on_widget_change)
                    self._tables[data_key] = tbl
                    self._add_table_tab(name, tbl)

            self._values = merged
            self._refresh_visibility()
            if HAS_SECTIONS:
                self._sync_section_models(initial=True)
            if 0 <= current_tab < self.tabs.count():
                self.tabs.setCurrentIndex(current_tab)
        finally:
            self._syncing = False

    def _add_table_tab(self, name: str, tbl: DataTable) -> None:
        if HAS_GENERATE and name == "layers":
            page = QWidget()
            vbox = QVBoxLayout(page)
            vbox.setContentsMargins(0, 0, 0, 0)
            vbox.setSpacing(6)
            bar = QHBoxLayout()
            bar.setContentsMargins(8, 8, 8, 0)
            btn_gen = QPushButton(say(self.lang, "Auto-Generate Layers", "Tabakaları Otomatik Üret"))
            btn_gen.setObjectName("settleSecondaryBtn")
            btn_gen.clicked.connect(self.generateRequested.emit)
            bar.addWidget(btn_gen)
            bar.addStretch(1)
            vbox.addLayout(bar)
            vbox.addWidget(tbl, 1)
            self.tabs.addTab(page, _section_label(name, self.lang))
        else:
            self.tabs.addTab(tbl, _section_label(name, self.lang))

    def _add_groups_tab(
        self,
        name: str,
        spec: dict,
        values: dict,
        study_vars_spec: dict | None = None,
    ) -> None:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(10)

        if HAS_SUGGEST and name == "wall":
            bar = QHBoxLayout()
            btn_sug = QPushButton(
                say(self.lang, "Suggest Preliminary Dimensions", "Ön Boyut Öner")
            )
            btn_sug.setObjectName("settleSecondaryBtn")
            btn_sug.clicked.connect(self.suggestRequested.emit)
            bar.addWidget(btn_sug)
            bar.addStretch(1)
            vbox.addLayout(bar)

        for grp in spec.get("groups", []):
            box = QGroupBox(str(grp.get("title", "")))
            form = QFormLayout(box)
            form.setSpacing(8)
            for field in grp.get("fields", []):
                key = field["key"]
                kind = field.get("kind", "number")
                val = values.get(key, field.get("default"))
                editor = self._create_field_editor(field, val)
                self._field_widgets[key] = (kind, editor)
                if kind == "check":
                    editor.setText(str(field.get("label", key)))
                    form.addRow("", editor)
                    self._field_rows.append((field, None, editor))
                else:
                    lbl = QLabel(str(field.get("label", key)))
                    lbl.setWordWrap(True)
                    form.addRow(lbl, editor)
                    self._field_rows.append((field, lbl, editor))
            note = grp.get("note")
            if note:
                lbl_note = QLabel(str(note))
                lbl_note.setObjectName("settleHintLabel")
                lbl_note.setWordWrap(True)
                form.addRow(lbl_note)
            vbox.addWidget(box)
            self._group_boxes.append((grp, box))

        if study_vars_spec is not None and HAS_STUDY:
            box_vars = QGroupBox(
                say(self.lang, "Study Variables", "Çalışma Değişkenleri")
            )
            sv_layout = QVBoxLayout(box_vars)
            sv_layout.setContentsMargins(8, 10, 8, 8)
            self.study_vars_editor = StudyVariablesEditor(
                study_vars_spec.get("columns", []), lang=self.lang, parent=self
            )
            self.study_vars_editor.set_rows(values.get("study_variables") or [], emit=False)
            self.study_vars_editor.changed.connect(self._on_widget_change)
            sv_layout.addWidget(self.study_vars_editor)
            vbox.addWidget(box_vars, 1)

        if (HAS_STUDY and name == "study") or (HAS_HEIGHTS and name == "heights"):
            run_row = QHBoxLayout()
            run_row.addStretch(1)
            self.btn_run_study = QPushButton(
                say(self.lang, "Run Height Study", "Yükseklik Çalışmasını Başlat")
                if HAS_HEIGHTS and name == "heights"
                else say(self.lang, "Run Study", "Çalışmayı Başlat")
            )
            self.btn_run_study.setObjectName("settlePrimaryBtn")
            self.btn_run_study.clicked.connect(self.studyRunRequested.emit)
            run_row.addWidget(self.btn_run_study)
            vbox.addLayout(run_row)

        vbox.addStretch(1)
        self.tabs.addTab(_scrollable(page), _section_label(name, self.lang))

    def _create_field_editor(self, field: dict, val) -> QWidget:
        kind = field.get("kind", "number")
        key = field["key"]
        if kind == "number":
            lo = -1e9 if field.get("min") is None else float(field["min"])
            hi = 1e9 if field.get("max") is None else float(field["max"])
            dec = int(field.get("decimals", 2))
            step = float(field.get("step") or (1.0 if dec == 0 else 10 ** (-min(dec, 2))))
            editor = NumericField(lo, hi, dec, step, str(field.get("unit", "")))
            try:
                raw_val = field.get("default", 0.0) if val in (None, "") else val
                editor.setValue(float(raw_val))
            except (TypeError, ValueError):
                editor.setValue(float(field.get("default", 0.0) or 0.0))
            editor.valueChanged.connect(self._on_widget_change)
            return editor
        if kind == "check":
            chk = QCheckBox()
            chk.setChecked(bool(val))
            chk.stateChanged.connect(self._on_widget_change)
            return chk
        if kind == "select":
            cb = QComboBox()
            for opt in field.get("options", []):
                cb.addItem(str(opt.get("label", opt.get("value", ""))), opt.get("value"))
            idx = cb.findData(val)
            if idx >= 0:
                cb.setCurrentIndex(idx)
            elif val is not None and val != "":
                cb.addItem(str(val), val)
                cb.setCurrentIndex(cb.count() - 1)
            if HAS_SECTIONS and key == "selected_manufacturer":
                cb.currentIndexChanged.connect(self._on_manufacturer_changed)
            else:
                cb.currentIndexChanged.connect(self._on_widget_change)
            return cb
        ed = QLineEdit("" if val is None else str(val))
        ed.textChanged.connect(self._on_widget_change)
        return ed

    def _on_manufacturer_changed(self, *_args) -> None:
        if self._syncing:
            return
        self._sync_section_models(initial=False)
        self._on_widget_change()

    def _sync_section_models(self, initial: bool = False) -> None:
        if not self._sections_catalog:
            return
        m_pair = self._field_widgets.get("selected_manufacturer")
        s_pair = self._field_widgets.get("selected_section_model")
        if not m_pair or not s_pair:
            return
        cb_man, cb_sec = m_pair[1], s_pair[1]
        if not isinstance(cb_man, QComboBox) or not isinstance(cb_sec, QComboBox):
            return
        man = cb_man.currentData()
        models = self._sections_catalog.get(man, [])
        prev = self._values.get("selected_section_model") if initial else cb_sec.currentData()
        cb_sec.blockSignals(True)
        cb_sec.clear()
        for item in models:
            name = item["name"] if isinstance(item, dict) else str(item)
            cb_sec.addItem(name, name)
        idx = cb_sec.findData(prev)
        if idx >= 0:
            cb_sec.setCurrentIndex(idx)
        cb_sec.blockSignals(False)

    def _on_widget_change(self, *_args) -> None:
        if self._syncing:
            return
        self._refresh_visibility()
        self.inputsChanged.emit()

    def _refresh_visibility(self) -> None:
        vals = self.get_values()
        for grp, box in self._group_boxes:
            box.setVisible(_conditions_match(grp, vals))
        for field, lbl, editor in self._field_rows:
            vis = _conditions_match(field, vals)
            if lbl is not None:
                lbl.setVisible(vis)
            editor.setVisible(vis)

    def set_study_choices(self, choices: list[dict]) -> None:
        if self.study_vars_editor is not None:
            self.study_vars_editor.set_choices(choices)

    def get_values(self) -> dict:
        out = copy.deepcopy(self._defaults)
        for key, (kind, widget) in self._field_widgets.items():
            if kind == "number" and isinstance(widget, NumericField):
                out[key] = widget.value()
            elif kind == "check" and isinstance(widget, QCheckBox):
                out[key] = widget.isChecked()
            elif kind == "select" and isinstance(widget, QComboBox):
                out[key] = widget.currentData()
            elif isinstance(widget, QLineEdit):
                out[key] = widget.text().strip()
        for data_key, tbl in self._tables.items():
            out[data_key] = tbl.get_rows()
        if self.study_vars_editor is not None:
            out["study_variables"] = self.study_vars_editor.get_rows()
        return out

    def set_values(self, values: dict) -> None:
        merged = {**self._defaults, **values}
        self._syncing = True
        try:
            self._values = merged
            for key, (kind, widget) in self._field_widgets.items():
                if key not in merged:
                    continue
                val = merged[key]
                if kind == "number" and isinstance(widget, NumericField):
                    if val is not None and val != "":
                        widget.setValue(float(val))
                elif kind == "check" and isinstance(widget, QCheckBox):
                    widget.setChecked(bool(val))
                elif kind == "select" and isinstance(widget, QComboBox):
                    idx = widget.findData(val)
                    if idx >= 0:
                        widget.setCurrentIndex(idx)
                elif isinstance(widget, QLineEdit):
                    widget.setText("" if val is None else str(val))
            if HAS_SECTIONS:
                self._sync_section_models(initial=True)
            for data_key, tbl in self._tables.items():
                if data_key in merged:
                    tbl.set_rows(merged[data_key], emit=False)
            if self.study_vars_editor is not None and "study_variables" in merged:
                self.study_vars_editor.set_rows(merged["study_variables"], emit=False)
            self._refresh_visibility()
        finally:
            self._syncing = False
