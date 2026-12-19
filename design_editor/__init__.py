"""Standalone Design editor with local theme and window geometry."""
from pathlib import Path

from .qt_env import configure_font_dir
from .window_geometry import geometry_for_screen

configure_font_dir()

_ROOT = Path(__file__).resolve().parent
_THEME = {
    'editor': '#151517', 'panel': '#1b1b1e', 'input': '#1e1e21',
    'border': '#35353b', 'border_soft': '#29292e', 'fg': '#e7e6e3',
    'fg_bright': '#f0efec', 'fg_dim': '#b2b1b8', 'fg_faint': '#909098',
    'accent': '#c7c3bc', 'accent_hover': '#37373d', 'success': '#a9bda6',
    'danger': '#d39b9e', 'warn': '#c4b598', 'hover': '#303035',
    'caret': '#c7c3bc', 'button': '#242428', 'accent_bright': '#d8d4cd',
}


_STYLE_SET = False


def _ensure_style():
    """Set the Qt Quick style once per process.

    ``QQuickStyle.setStyle`` warns if it is called after Qt Quick Controls 2
    has already been imported, so repeated window creation must not re-apply it.
    """
    global _STYLE_SET
    if _STYLE_SET:
        return
    from PySide6.QtQuickControls2 import QQuickStyle
    QQuickStyle.setStyle('Basic')
    _STYLE_SET = True


def create_window(initial_project='', show_setup=True, width=1280, height=800):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine
    from .backend import EditorBackend

    _ensure_style()
    app = QGuiApplication.instance()
    geometry = geometry_for_screen(app.primaryScreen(), width, height)
    engine = QQmlApplicationEngine()
    backend = EditorBackend(engine)
    ctx = engine.rootContext()
    backend.expose(ctx)
    ctx.setContextProperty('panelTheme', _THEME)
    ctx.setContextProperty('startGeometry', geometry)
    ctx.setContextProperty('initialProject', Path(initial_project).expanduser().absolute().as_uri() if initial_project else '')
    ctx.setContextProperty('showProjectSetup', show_setup and not initial_project)
    ctx.setContextProperty('enableAssetPreload', True)
    engine.load(QUrl.fromLocalFile(str(_ROOT / 'Panel.qml')))
    if not engine.rootObjects():
        backend.shutdown()
        raise RuntimeError('Could not load the Design editor. See QML errors above.')
    window = engine.rootObjects()[0]
    window.finished.connect(backend.shutdown)
    return engine, backend, window
