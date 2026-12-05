"""Command line interface and desktop launcher for SlipSurfaceIQ Wall."""
from __future__ import annotations

import argparse
import json
import sys

from . import APP_NAME, __version__


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="slipsurface-wall",
        description=(
            "SlipSurfaceIQ Wall — Reinforced concrete retaining wall stability, seismic "
            "spectrum, rebar design & DXF."
        ),
    )
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    parser.add_argument("--lang", default="tr", choices=["tr", "en"])
    sub = parser.add_subparsers(dest="command")

    gui = sub.add_parser("gui", help="launch the native PySide6 desktop interface (default)")
    gui.add_argument("project", nargs="?", default=None)
    gui.add_argument("--lang", default=None, choices=["tr", "en"])

    run = sub.add_parser("run", help="analyse a project file from the command line")
    run.add_argument("project")
    run.add_argument("-o", "--out", default=None, help="report path (.pdf / .html / .docx)")
    run.add_argument("--lang", default=None, choices=["tr", "en"])

    ex = sub.add_parser("example", help="write a starter project file")
    ex.add_argument("-o", "--out", default="project.wall")

    args = parser.parse_args(argv)
    command = args.command or "gui"
    lang = getattr(args, "lang", None) or "tr"

    try:
        if command == "gui":
            from .ui.main_window import launch_gui

            return launch_gui(lang=lang, project_path=getattr(args, "project", None))

        from .core.web.session import Session

        session = Session(lang=lang, theme="dark")
        if command == "example":
            payload = session.project_file(session.meta()["defaults"])
            with open(args.out, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2, ensure_ascii=False)
            print(args.out)
            return 0

        with open(args.project, encoding="utf-8") as fh:
            data = json.load(fh)
        values = session.load_project(data)["values"]
        res = session.analyse(values)
        print(res.get("text", ""))
        if args.out:
            fmt = args.out.lower().rsplit(".", 1)[-1]
            session.report(fmt if fmt in ("pdf", "html", "docx") else "pdf", args.out)
            print(args.out)
        return 0
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"{APP_NAME}: {exc}", file=sys.stderr)
        return 1
