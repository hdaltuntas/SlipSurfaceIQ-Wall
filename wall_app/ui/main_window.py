"""Main PySide6 window for standalone SlipSurfaceIQ Wall."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, __version__
from ..core import render
from ..core.web.session import Session
from .about import AboutDialog
from .input_panel import InputPanel
from .results_panel import ResultsPanel
from .theme import app_icon, stylesheet
from .widgets import HeaderBar, say

PROJECT_EXT = "wall"
HAS_STUDY = False
HAS_HEIGHTS = False
HAS_GENERATE = False
HAS_SUGGEST = True
HAS_DXF = True
MOD_KEY = "wall"


class MainWindow(QMainWindow):
    """Dedicated single-window PySide6 desktop workbench for SlipSurfaceIQ Wall."""

    def __init__(self, lang: str = "tr", project_path: Optional[str] = None, parent=None):
        super().__init__(parent)
        self.lang = lang if lang in ("tr", "en") else "tr"
        self.session = Session(lang=self.lang, theme="dark")
        self.project_path: Optional[Path] = None
        self.dirty = False
        self._last_result: Optional[dict] = None

        self.setWindowIcon(app_icon())
        self.resize(1420, 880)
        self.setMinimumSize(1040, 680)

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(120)
        self._poll_timer.timeout.connect(self._poll_background_job)

        self._build_menus()
        self._build_body()

        meta = self.session.meta()
        self.input_panel.build_from_meta(meta, meta.get("defaults"), lang=self.lang)
        self.results_panel.update_meta(meta, self.lang)
        self._refresh_study_choices()
        self.retranslate_chrome(self.lang)

        if project_path:
            self.open_project_file(project_path)
        else:
            self.run_analysis(show_errors=False)
            self._set_dirty(False)

    # ------------------------------------------------------------------ Menus & Body
    def _build_menus(self) -> None:
        bar = self.menuBar()

        self.menu_file = bar.addMenu("")
        self.act_new = QAction(self)
        self.act_new.setShortcut(QKeySequence.StandardKey.New)
        self.act_new.triggered.connect(self.new_project)

        self.act_open = QAction(self)
        self.act_open.setShortcut(QKeySequence.StandardKey.Open)
        self.act_open.triggered.connect(self.open_project_dialog)

        self.act_save = QAction(self)
        self.act_save.setShortcut(QKeySequence.StandardKey.Save)
        self.act_save.triggered.connect(self.save_project)

        self.act_save_as = QAction(self)
        self.act_save_as.setShortcut(QKeySequence.StandardKey.SaveAs)
        self.act_save_as.triggered.connect(self.save_project_as)

        self.menu_export = self.menu_file.addMenu("")
        self.act_export_pdf = QAction("PDF (.pdf)", self)
        self.act_export_pdf.triggered.connect(lambda: self.export_report("pdf"))
        self.act_export_html = QAction("HTML (.html)", self)
        self.act_export_html.triggered.connect(lambda: self.export_report("html"))
        self.act_export_docx = QAction("Word (.docx)", self)
        self.act_export_docx.triggered.connect(lambda: self.export_report("docx"))
        self.menu_export.addAction(self.act_export_pdf)
        self.menu_export.addAction(self.act_export_html)
        self.menu_export.addAction(self.act_export_docx)
        if HAS_DXF:
            self.act_export_dxf = QAction("CAD Drawing (.dxf)", self)
            self.act_export_dxf.triggered.connect(self.export_dxf)
            self.menu_export.addAction(self.act_export_dxf)

        self.act_quit = QAction(self)
        self.act_quit.setShortcut(QKeySequence.StandardKey.Quit)
        self.act_quit.triggered.connect(self.close)

        self.menu_file.addAction(self.act_new)
        self.menu_file.addAction(self.act_open)
        self.menu_file.addSeparator()
        self.menu_file.addAction(self.act_save)
        self.menu_file.addAction(self.act_save_as)
        self.menu_file.addSeparator()
        self.menu_file.addMenu(self.menu_export)
        self.menu_file.addSeparator()
        self.menu_file.addAction(self.act_quit)

        self.menu_analysis = bar.addMenu("")
        self.act_run = QAction(self)
        self.act_run.setShortcuts([QKeySequence("F5"), QKeySequence("Ctrl+Return")])
        self.act_run.triggered.connect(self.run_analysis)
        self.menu_analysis.addAction(self.act_run)

        if HAS_STUDY or HAS_HEIGHTS:
            self.menu_analysis.addSeparator()
            self.act_study_run = QAction(self)
            self.act_study_run.triggered.connect(self.start_study)
            self.act_study_cancel = QAction(self)
            self.act_study_cancel.setEnabled(False)
            self.act_study_cancel.triggered.connect(self.cancel_study)
            self.menu_analysis.addAction(self.act_study_run)
            self.menu_analysis.addAction(self.act_study_cancel)

        self.menu_view = bar.addMenu("")
        self.act_lang_tr = QAction("Türkçe", self)
        self.act_lang_tr.setCheckable(True)
        self.act_lang_tr.triggered.connect(lambda: self.set_language("tr"))
        self.act_lang_en = QAction("English", self)
        self.act_lang_en.setCheckable(True)
        self.act_lang_en.triggered.connect(lambda: self.set_language("en"))
        self.menu_view.addAction(self.act_lang_tr)
        self.menu_view.addAction(self.act_lang_en)

        self.menu_help = bar.addMenu("")
        self.act_about = QAction(self)
        self.act_about.triggered.connect(self.show_about)
        self.menu_help.addAction(self.act_about)

    def _build_body(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(8)

        self.header_bar = HeaderBar(self.lang, self)
        self.header_bar.newRequested.connect(self.new_project)
        self.header_bar.openRequested.connect(self.open_project_dialog)
        self.header_bar.saveRequested.connect(self.save_project)
        self.header_bar.exportPdfRequested.connect(lambda: self.export_report("pdf"))
        self.header_bar.exportDxfRequested.connect(self.export_dxf)
        self.header_bar.languageToggled.connect(self.toggle_language)
        self.header_bar.calculateRequested.connect(self.run_analysis)
        root.addWidget(self.header_bar)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.input_panel = InputPanel(self.lang, self)
        self.results_panel = ResultsPanel(self.lang, self)
        self.input_panel.setMinimumWidth(420)
        self.results_panel.setMinimumWidth(520)

        self.input_panel.inputsChanged.connect(self._on_inputs_changed)
        self.input_panel.studyRunRequested.connect(self.start_study)
        self.input_panel.generateRequested.connect(self.generate_layers)
        self.input_panel.suggestRequested.connect(self.suggest_dimensions)

        self.results_panel.analysisFigureRequested.connect(self._draw_analysis_figure)
        self.results_panel.studyFigureRequested.connect(self._draw_study_figure)
        self.results_panel.studyRunRequested.connect(self.start_study)
        self.results_panel.studyCancelRequested.connect(self.cancel_study)
        self.results_panel.exportCsvRequested.connect(lambda: self.export_study("csv"))
        self.results_panel.exportXlsxRequested.connect(lambda: self.export_study("xlsx"))
        self.results_panel.exportPdfRequested.connect(lambda: self.export_report("pdf"))
        self.results_panel.exportHtmlRequested.connect(lambda: self.export_report("html"))
        self.results_panel.exportDocxRequested.connect(lambda: self.export_report("docx"))
        self.results_panel.exportDxfRequested.connect(self.export_dxf)

        self.splitter.addWidget(self.input_panel)
        self.splitter.addWidget(self.results_panel)
        self.splitter.setSizes([540, 860])
        self.splitter.setStretchFactor(0, 4)
        self.splitter.setStretchFactor(1, 6)
        root.addWidget(self.splitter, 1)

        self.setCentralWidget(central)
        self.statusBar().showMessage(say(self.lang, "Ready.", "Hazır."))

    # ------------------------------------------------------------------ Language & Chrome
    def toggle_language(self) -> None:
        self.set_language("en" if self.lang == "tr" else "tr")

    def set_language(self, lang: str) -> None:
        if lang not in ("tr", "en") or lang == self.lang:
            return
        values = self.input_panel.get_values()
        was_dirty = self.dirty
        self.lang = lang
        self.session.set_language(lang)
        meta = self.session.meta()
        self.input_panel.build_from_meta(meta, values, lang=lang)
        self.results_panel.update_meta(meta, lang)
        self._refresh_study_choices()
        self.retranslate_chrome(lang)
        self.run_analysis(show_errors=False)
        if HAS_STUDY and self.session.state().get("has_study"):
            self.results_panel.set_study_payload(self.session.study_payload())
        elif HAS_HEIGHTS and self.session.state().get("has_heights"):
            self.results_panel.set_study_payload(self.session.heights_payload())
        self._set_dirty(was_dirty)

    def retranslate_chrome(self, lang: str) -> None:
        self.menu_file.setTitle(say(lang, "&File", "&Dosya"))
        self.act_new.setText(say(lang, "&New Project", "&Yeni Proje"))
        self.act_open.setText(say(lang, "&Open…", "&Aç…"))
        self.act_save.setText(say(lang, "&Save", "&Kaydet"))
        self.act_save_as.setText(say(lang, "Save &As…", "&Farklı Kaydet…"))
        self.menu_export.setTitle(say(lang, "Export Report", "Raporu Dışa Aktar"))
        self.act_quit.setText(say(lang, "&Exit", "&Çıkış"))

        self.menu_analysis.setTitle(say(lang, "&Analysis", "&Analiz"))
        self.act_run.setText(say(lang, "Run Analysis", "Analizi Çalıştır"))
        if HAS_STUDY or HAS_HEIGHTS:
            self.act_study_run.setText(say(lang, "Run Study", "Çalışmayı Başlat"))
            self.act_study_cancel.setText(say(lang, "Cancel Study", "Çalışmayı İptal Et"))

        self.menu_view.setTitle(say(lang, "&View", "&Görünüm"))
        self.act_lang_tr.setChecked(lang == "tr")
        self.act_lang_en.setChecked(lang == "en")

        self.menu_help.setTitle(say(lang, "&Help", "&Yardım"))
        self.act_about.setText(say(lang, f"About {APP_NAME}", f"{APP_NAME} Hakkında"))

        self.header_bar.retranslate(lang)
        self._update_window_title()

    def _update_window_title(self) -> None:
        name = self.project_path.name if self.project_path else say(self.lang, "Untitled", "Adsız Proje")
        star = " *" if self.dirty else ""
        self.setWindowTitle(f"{name}{star} — {APP_NAME} v{__version__}")

    def _set_dirty(self, dirty: bool) -> None:
        self.dirty = dirty
        self._update_window_title()

    def _on_inputs_changed(self) -> None:
        self._set_dirty(True)
        self._refresh_study_choices()

    def _refresh_study_choices(self) -> None:
        if not HAS_STUDY:
            return
        try:
            resp = self.session.study_variables(self.input_panel.get_values())
            self.input_panel.set_study_choices(resp.get("choices", []))
        except Exception:
            pass

    # ------------------------------------------------------------------ Analysis & Figures
    def run_analysis(self, show_errors: bool = True) -> bool:
        values = self.input_panel.get_values()
        try:
            res = self.session.analyse(values)
        except Exception as exc:
            msg = str(exc)
            self.statusBar().showMessage(msg)
            if show_errors:
                QMessageBox.warning(
                    self,
                    say(self.lang, "Input Validation Error", "Girdi Doğrulama Hatası"),
                    msg,
                )
            return False

        self._last_result = res
        self.results_panel.set_result(res)
        self.statusBar().showMessage(
            f"{say(self.lang, 'Analysis complete.', 'Analiz tamamlandı.')}  "
            f"{res.get('headline', '')}"
        )
        return True

    def _draw_analysis_figure(self, key: str) -> None:
        if not key:
            return
        try:
            if MOD_KEY == "spwa":
                if self.session.engine is None:
                    return
                fig = render.analysis_figure(
                    self.session.wall,
                    self.session.engine,
                    self.session.bs,
                    key,
                    self.lang,
                    "dark",
                )
            elif MOD_KEY in ("msew", "wall"):
                if self.session.wall is None:
                    return
                fig = render.analysis_figure(self.session.wall, key, self.lang, "dark")
            else:
                if self.session.analysis is None:
                    return
                fig = render.analysis_figure(self.session.analysis, key, self.lang, "dark")
            self.results_panel.analysis_plot.set_figure(fig)
        except Exception as exc:
            self.results_panel.analysis_plot.clear_plot(str(exc))

    def _draw_study_figure(self, view: str, output: str) -> None:
        try:
            if HAS_STUDY and self.session.study is not None and self.session.study.rows:
                fig = render.study_figure(
                    self.session.study,
                    view,
                    output or "FS",
                    self.lang,
                    "dark",
                )
                self.results_panel.study_plot.set_figure(fig)
            elif HAS_HEIGHTS and self.session.heights is not None and self.session.heights.rows:
                fig = render.height_figure(self.session.heights, view, self.lang, "dark")
                self.results_panel.study_plot.set_figure(fig)
        except Exception as exc:
            self.results_panel.study_plot.clear_plot(str(exc))

    # ------------------------------------------------------------------ Special Module Actions
    def generate_layers(self) -> None:
        if not HAS_GENERATE:
            return
        try:
            resp = self.session.generate(self.input_panel.get_values())
            if resp.get("ok") and "layers" in resp:
                vals = self.input_panel.get_values()
                vals["layers"] = resp["layers"]
                self.input_panel.set_values(vals)
                self._set_dirty(True)
                self.run_analysis(show_errors=False)
                self.statusBar().showMessage(
                    say(self.lang, "Reinforcement layers generated.", "Donatı tabakaları üretildi.")
                )
        except Exception as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))

    def suggest_dimensions(self) -> None:
        if not HAS_SUGGEST:
            return
        try:
            resp = self.session.suggest(self.input_panel.get_values())
            if resp.get("ok") and "values" in resp:
                vals = self.input_panel.get_values()
                vals.update(resp["values"])
                self.input_panel.set_values(vals)
                self._set_dirty(True)
                self.run_analysis(show_errors=False)
                self.statusBar().showMessage(
                    say(self.lang, "Preliminary dimensions applied.", "Ön boyutlar uygulandı.")
                )
        except Exception as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))

    # ------------------------------------------------------------------ Study / Height Study
    def start_study(self) -> None:
        if not (HAS_STUDY or HAS_HEIGHTS):
            return
        values = self.input_panel.get_values()
        if not self.run_analysis(show_errors=True):
            return
        resp = (
            self.session.start_heights(values)
            if HAS_HEIGHTS
            else self.session.start_study(values)
        )
        if not resp.get("ok"):
            QMessageBox.information(
                self,
                say(self.lang, "Study", "Çalışma"),
                str(
                    resp.get("error")
                    or say(self.lang, "Could not start study.", "Çalışma başlatılamadı.")
                ),
            )
            return

        self.results_panel.tabs.setCurrentIndex(2)
        self.results_panel.set_study_running(
            True, say(self.lang, "Running study…", "Çalışma çalıştırılıyor…")
        )
        self.act_study_run.setEnabled(False)
        self.act_study_cancel.setEnabled(True)
        if self.input_panel.btn_run_study is not None:
            self.input_panel.btn_run_study.setEnabled(False)
        self._poll_timer.start()

    def cancel_study(self) -> None:
        if HAS_STUDY or HAS_HEIGHTS:
            self.session.cancel()

    def _poll_background_job(self) -> None:
        st = self.session.state()
        job = st.get("job")
        if job == "running":
            self.results_panel.set_study_progress(int(st.get("done", 0)), int(st.get("total", 0)))
            return
        self._poll_timer.stop()
        self.results_panel.set_study_running(False)
        self.act_study_run.setEnabled(True)
        self.act_study_cancel.setEnabled(False)
        if self.input_panel.btn_run_study is not None:
            self.input_panel.btn_run_study.setEnabled(True)
        if job == "error":
            QMessageBox.warning(
                self,
                say(self.lang, "Study Error", "Çalışma Hatası"),
                str(st.get("error", "Error")),
            )
            return
        payload = self.session.heights_payload() if HAS_HEIGHTS else self.session.study_payload()
        note = str(st.get("note", ""))
        self.results_panel.set_study_payload(payload, note=note)
        if note:
            self.statusBar().showMessage(note)

    # ------------------------------------------------------------------ Exports
    def export_report(self, fmt: str) -> None:
        if self._last_result is None and not self.run_analysis(show_errors=True):
            return
        ext = fmt.lower()
        filters = {
            "pdf": "PDF (*.pdf)",
            "html": "HTML (*.html *.htm)",
            "docx": "Word (*.docx)",
        }
        default_stem = self.project_path.stem if self.project_path else f"{MOD_KEY}_report"
        path, _ = QFileDialog.getSaveFileName(
            self,
            say(self.lang, f"Export {ext.upper()} Report", f"{ext.upper()} Raporu Dışa Aktar"),
            f"{default_stem}.{ext}",
            filters.get(ext, "All Files (*)"),
        )
        if not path:
            return
        if not path.lower().endswith(f".{ext}"):
            path += f".{ext}"
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.session.report(ext, path)
            self.statusBar().showMessage(
                say(self.lang, f"Report saved: {path}", f"Rapor kaydedildi: {path}")
            )
        except Exception as exc:
            QMessageBox.critical(self, say(self.lang, "Export Error", "Dışa Aktarma Hatası"), str(exc))
        finally:
            QApplication.restoreOverrideCursor()

    def export_dxf(self) -> None:
        if not HAS_DXF:
            return
        if self._last_result is None and not self.run_analysis(show_errors=True):
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            say(self.lang, "Export DXF Drawing", "DXF Çizimini Dışa Aktar"),
            "retaining_wall.dxf",
            "AutoCAD DXF (*.dxf)",
        )
        if not path:
            return
        if not path.lower().endswith(".dxf"):
            path += ".dxf"
        try:
            raw = self.session.dxf()
            Path(path).write_bytes(raw)
            self.statusBar().showMessage(
                say(self.lang, f"DXF saved: {path}", f"DXF kaydedildi: {path}")
            )
        except Exception as exc:
            QMessageBox.critical(self, say(self.lang, "DXF Error", "DXF Hatası"), str(exc))

    def export_study(self, kind: str) -> None:
        if not (HAS_STUDY or HAS_HEIGHTS):
            return
        ext = "xlsx" if kind == "xlsx" else "csv"
        filt = "Excel (*.xlsx)" if ext == "xlsx" else "CSV (*.csv)"
        path, _ = QFileDialog.getSaveFileName(
            self,
            say(self.lang, f"Export Study ({ext.upper()})", f"Çalışma Çıktısı ({ext.upper()})"),
            f"{MOD_KEY}_study.{ext}",
            filt,
        )
        if not path:
            return
        if not path.lower().endswith(f".{ext}"):
            path += f".{ext}"
        try:
            if HAS_HEIGHTS:
                self.session.export_heights(ext, path)
            else:
                self.session.export_study(ext, path)
            self.statusBar().showMessage(
                say(self.lang, f"Exported: {path}", f"Dışa aktarıldı: {path}")
            )
        except Exception as exc:
            QMessageBox.critical(self, say(self.lang, "Export Error", "Dışa Aktarma Hatası"), str(exc))

    # ------------------------------------------------------------------ Project Files
    def _confirm_discard(self) -> bool:
        if not self.dirty:
            return True
        reply = QMessageBox.question(
            self,
            say(self.lang, "Unsaved Changes", "Kaydedilmemiş Değişiklikler"),
            say(
                self.lang,
                "Save changes before continuing?",
                "Devam etmeden önce değişiklikler kaydedilsin mi?",
            ),
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Save:
            return self.save_project()
        return reply == QMessageBox.StandardButton.Discard

    def new_project(self) -> None:
        if not self._confirm_discard():
            return
        self.project_path = None
        meta = self.session.meta()
        self.input_panel.set_values(meta.get("defaults", {}))
        self.results_panel.clear_study()
        self.run_analysis(show_errors=False)
        self._set_dirty(False)

    def open_project_dialog(self) -> None:
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            say(self.lang, "Open Project", "Proje Aç"),
            "",
            f"Project (*.{PROJECT_EXT} *.json);;All Files (*)",
        )
        if path:
            self.open_project_file(path)

    def open_project_file(self, path: str) -> bool:
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            loaded = self.session.load_project(data)
            values = loaded["values"]
        except Exception as exc:
            QMessageBox.critical(self, say(self.lang, "Open Error", "Açma Hatası"), str(exc))
            return False
        self.project_path = Path(path)
        self.input_panel.set_values(values)
        self.results_panel.clear_study()
        self.run_analysis(show_errors=False)
        self._set_dirty(False)
        self.statusBar().showMessage(say(self.lang, f"Opened: {path}", f"Açıldı: {path}"))
        return True

    def save_project(self) -> bool:
        if self.project_path is None:
            return self.save_project_as()
        return self._write_project(self.project_path)

    def save_project_as(self) -> bool:
        default_name = str(self.project_path) if self.project_path else f"project.{PROJECT_EXT}"
        path, _ = QFileDialog.getSaveFileName(
            self,
            say(self.lang, "Save Project", "Projeyi Kaydet"),
            default_name,
            f"Project (*.{PROJECT_EXT});;JSON (*.json)",
        )
        if not path:
            return False
        if not (path.lower().endswith(f".{PROJECT_EXT}") or path.lower().endswith(".json")):
            path += f".{PROJECT_EXT}"
        return self._write_project(Path(path))

    def _write_project(self, path: Path) -> bool:
        try:
            payload = self.session.project_file(self.input_panel.get_values())
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2, ensure_ascii=False)
            self.project_path = path
            self._set_dirty(False)
            self.statusBar().showMessage(say(self.lang, f"Saved: {path}", f"Kaydedildi: {path}"))
            return True
        except Exception as exc:
            QMessageBox.critical(self, say(self.lang, "Save Error", "Kaydetme Hatası"), str(exc))
            return False

    def show_about(self) -> None:
        AboutDialog(self.lang, self).exec()

    def closeEvent(self, event: QCloseEvent) -> None:
        self._poll_timer.stop()
        if HAS_STUDY or HAS_HEIGHTS:
            self.session.cancel()
        if not self._confirm_discard():
            event.ignore()
            return
        event.accept()


def launch_gui(lang: str = "tr", project_path: Optional[str] = None) -> int:
    if os.environ.get("QT_QPA_PLATFORM") == "":
        os.environ.pop("QT_QPA_PLATFORM", None)
    app = QApplication.instance() or QApplication([])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setWindowIcon(app_icon())
    app.setStyleSheet(stylesheet())
    window = MainWindow(lang=lang, project_path=project_path)
    window.show()
    return app.exec()
