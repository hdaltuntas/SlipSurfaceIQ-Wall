"""Capture verified Nordic Dark PySide6 screenshots of SlipSurfaceIQ Wall."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from wall_app.ui.main_window import MainWindow  # noqa: E402
from wall_app.ui.theme import stylesheet  # noqa: E402


def main() -> int:
    out_dir = ROOT / "docs" / "screenshots"
    out_dir.mkdir(parents=True, exist_ok=True)

    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(stylesheet())

    win = MainWindow(lang="tr")
    win.resize(1420, 860)
    win.show()
    app.processEvents()
    win.grab().save(str(out_dir / "wall-summary-dark.png"))

    win.results_panel.tabs.setCurrentIndex(1)
    figs = list(win._last_result.get("figures") or [])
    chosen = "section" if "section" in figs else (figs[0] if figs else "")
    if chosen:
        win.results_panel.analysis_plot._select_view(chosen)
    app.processEvents()
    win.grab().save(str(out_dir / "wall-chart-dark.png"))

    chosen2 = "reinforcement" if "reinforcement" in figs else (figs[1] if len(figs) > 1 else chosen)
    if chosen2 and win.input_panel.tabs.count() > 1:
        win.input_panel.tabs.setCurrentIndex(1)
        win.results_panel.analysis_plot._select_view(chosen2)
        app.processEvents()
        win.grab().save(str(out_dir / "wall-chart2-dark.png"))

    win.dirty = False
    win.close()
    print("Captured screenshots in", out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
