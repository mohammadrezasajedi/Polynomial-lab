"""Windows-friendly entry point for source and PyInstaller builds."""

from __future__ import annotations

import os
from pathlib import Path
import sys
from threading import Timer
import webbrowser


def _bundle_directory() -> Path:
    """Return the directory containing bundled application resources."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def _application_directory() -> Path:
    """Return a writable directory beside the executable or source tree."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _configure_z3() -> None:
    """Expose an optional bundled z3.exe to the nonnegativity analyzer."""
    z3_directory = _bundle_directory() / "bin"
    if z3_directory.is_dir():
        os.environ["PATH"] = f"{z3_directory}{os.pathsep}{os.environ.get('PATH', '')}"


_configure_z3()

from app.ui.web import create_app  # noqa: E402  (PATH must be prepared first)


PORT = int(os.environ.get("POLYNOMIAL_LAB_PORT", "5000"))
DATA_DIRECTORY = _application_directory() / "data"
DATA_DIRECTORY.mkdir(parents=True, exist_ok=True)
app = create_app(database_path=DATA_DIRECTORY / "analyses.db")


def _open_browser() -> None:
    webbrowser.open_new(f"http://127.0.0.1:{PORT}")


if __name__ == "__main__":
    Timer(1.2, _open_browser).start()
    app.run(host="127.0.0.1", port=PORT, debug=False, use_reloader=False)
