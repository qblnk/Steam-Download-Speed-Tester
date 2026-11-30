from __future__ import annotations

import logging
import sys
import traceback

from config import APP_NAME, LOG_FILE, MIN_PYTHON, setup_logging


def main() -> int:
    setup_logging(verbose="--verbose" in sys.argv)
    logger = logging.getLogger(__name__)
    logger.info("Starting %s", APP_NAME)

    if sys.version_info < MIN_PYTHON:
        required = ".".join(str(part) for part in MIN_PYTHON)
        current = ".".join(str(part) for part in sys.version_info[:3])
        message = f"Требуется Python {required}+, запущен {current}."
        logger.critical(message)
        print(message, file=sys.stderr)
        return 1

    try:
        import tkinter as tk
        from tkinter import messagebox
    except ImportError:
        message = (
            "Tkinter не найден. Установите python3-tk (Linux) или переустановите "
            "Python с компонентом Tcl/Tk (Windows)."
        )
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

        app = SteamSpeedTesterApp()
        app.mainloop()
        return 0
    except Exception as exc:
        logger.critical("Fatal application error:\n%s", traceback.format_exc())
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                "Ошибка запуска",
                f"{type(exc).__name__}: {exc}\n\nПодробности:\n{LOG_FILE}",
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
