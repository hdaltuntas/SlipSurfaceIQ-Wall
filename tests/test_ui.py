"""Headless PySide6 UI, report export, and CLI tests for SlipSurfaceIQ Wall."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from wall_app.cli import main as cli_main
from wall_app.ui.about import AboutDialog
from wall_app.ui.main_window import MainWindow
from wall_app.ui.theme import stylesheet


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(stylesheet())
    return app


@pytest.fixture
def window(qapp):
    win = MainWindow(lang="tr")
    win.show()
    qapp.processEvents()
    yield win
    win.dirty = False
    win.close()
    qapp.processEvents()


def test_startup_analysis_and_results(window):
    assert window._last_result is not None
    assert window._last_result.get("ok") is True
    assert window.results_panel.report_text.toPlainText().strip()
    assert not window.dirty


def test_interactive_charts_render(window, qapp):
    window.results_panel.tabs.setCurrentIndex(1)
    figs = list(window._last_result.get("figures") or [])
    assert figs
    for key in figs[:4]:
        window.results_panel.analysis_plot._select_view(key)
        qapp.processEvents()
        assert window.results_panel.analysis_plot.figure is not None
        assert len(window.results_panel.analysis_plot.figure.axes) >= 1


def test_bilingual_switch_tr_en(window, qapp):
    before_text = window.results_panel.report_text.toPlainText()
    window.toggle_language()
    qapp.processEvents()
    assert window.lang == "en"
    en_text = window.results_panel.report_text.toPlainText()
    assert en_text and en_text != before_text
    window.toggle_language()
    qapp.processEvents()
    assert window.lang == "tr"


def test_project_save_and_reload(window, tmp_path):
    proj = tmp_path / "sample.wall"
    assert window._write_project(proj)
    assert proj.exists()
    assert window.open_project_file(str(proj))
    assert not window.dirty


def test_report_pdf_and_html_export(window, tmp_path):
    pdf = tmp_path / "out.pdf"
    html = tmp_path / "out.html"
    window.session.report("pdf", str(pdf))
    window.session.report("html", str(html))
    assert pdf.exists() and pdf.stat().st_size > 1500
    assert html.exists() and html.stat().st_size > 1000


def test_cli_example_and_run(tmp_path):
    proj = tmp_path / "demo.wall"
    assert cli_main(["example", "-o", str(proj)]) == 0
    assert proj.exists()
    assert cli_main(["--lang", "tr", "run", str(proj)]) == 0


def test_about_dialog(qapp):
    for lang in ("tr", "en"):
        dlg = AboutDialog(lang=lang)
        assert dlg.library_table.rowCount() >= 5
        assert "AGPL-3.0-only" in dlg.overview.toPlainText()
        dlg.close()
