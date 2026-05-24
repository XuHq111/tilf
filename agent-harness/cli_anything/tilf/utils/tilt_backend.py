"""Headless QApplication management for Tilf CLI operations.

Tilf's rendering engine is Qt (QImage/QPainter). We initialize a headless
QApplication so that all QImage operations work without a display.
"""

import sys
from typing import Optional

_app_instance: Optional["QApplication"] = None


def get_app() -> "QApplication":
    """Return (or create) a headless QApplication singleton."""
    global _app_instance
    if _app_instance is None:
        from PySide6.QtWidgets import QApplication

        _app_instance = QApplication.instance()
        if _app_instance is None:
            _app_instance = QApplication(sys.argv)
    return _app_instance


def ensure_app():
    """Ensure QApplication is initialized (call before any QImage/QPainter use)."""
    get_app()
