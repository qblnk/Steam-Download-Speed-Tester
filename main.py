from __future__ import annotations

import argparse
import logging
import sys
import traceback

import i18n
from config import APP_NAME, LOG_FILE, MIN_PYTHON, load_settings, setup_logging


def _cli_language(argv: list[str]) -> str | None:
    for index, item in enumerate(argv):
        for flag in ("--lang", "--language"):
            if item == flag and index + 1 < len(argv):
                return argv[index + 1]
            if item.startswith(f"{flag}="):
                return item.split("=", 1)[1]
    return None


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="SteamDownloadSpeedTester",
        description=i18n.t("cli.description"),
    )
    parser.add_argument(
        "--lang",
        "--language",
        dest="language",
        choices=list(i18n.LANGUAGE_CODES),
        default=None,
        metavar="CODE",
        help=i18n.t("cli.lang_help"),
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help=i18n.t("cli.verbose_help"),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    requested = _cli_language(argv)
    saved = str(load_settings().get("language") or "")
    language = i18n.set_language(requested or saved)

    args = _build_parser().parse_args(argv)
    language = i18n.set_language(args.language or language)

    setup_logging(verbose=args.verbose)
    logger = logging.getLogger(__name__)
    logger.info("Starting %s (language=%s)", APP_NAME, language)

    if sys.version_info < MIN_PYTHON:
        required = ".".join(str(part) for part in MIN_PYTHON)
        current = ".".join(str(part) for part in sys.version_info[:3])
        message = i18n.t("main.python_required", required=required, current=current)
        logger.critical(message)
        print(message, file=sys.stderr)
        return 1

    try:
        import tkinter as tk
        from tkinter import messagebox
    except ImportError:
        message = i18n.t("main.tkinter_missing")
        logger.critical(message)
        print(message, file=sys.stderr)
        return 1

    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError, ValueError):
            pass

    app = None
    try:
        from gui import SteamSpeedTesterApp

        app = SteamSpeedTesterApp(language=language)
        app.mainloop()
        return 0
    except Exception as exc:
        logger.critical("Fatal application error:\n%s", traceback.format_exc())
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                i18n.t("main.startup_error_title"),
                i18n.t(
                    "main.startup_error_text",
                    type=type(exc).__name__,
                    value=exc,
                    log=LOG_FILE,
                ),
                parent=root,
            )
            root.destroy()
        except Exception:
            print(f"Fatal error: {exc}", file=sys.stderr)
        return 1
    finally:
        if app is not None:
            try:
                app.destroy()
            except Exception:
                pass
        logger.info("Application stopped")


if __name__ == "__main__":
    raise SystemExit(main())
