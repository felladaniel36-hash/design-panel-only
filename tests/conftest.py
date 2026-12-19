"""Make ``design_editor`` importable when pytest runs from the repo root."""

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from design_editor.qt_env import configure_font_dir  # noqa: E402

configure_font_dir()


@pytest.fixture(scope='session')
def qapp():
    """One offscreen QGuiApplication for the whole test session."""
    pytest.importorskip('PySide6')
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    yield app

