"""Qt environment defaults that must be set before QApplication is created.

The PySide6 Windows wheel does not ship Qt's fonts folder, so Qt prints
"QFontDatabase: Cannot find font directory ...\\PySide6\\lib\\fonts" on every
start. On Windows, point Qt at the system fonts instead. An existing
QT_QPA_FONTDIR always wins.
"""
import os


def configure_font_dir():
    if os.environ.get('QT_QPA_FONTDIR'):
        return
    if os.name != 'nt':
        return
    fonts = os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts')
    if os.path.isdir(fonts):
        os.environ['QT_QPA_FONTDIR'] = fonts
