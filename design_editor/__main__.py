"""Open the standalone Design editor."""
import argparse
import sys


def main():
    from PySide6.QtWidgets import QApplication
    from . import create_window

    parser = argparse.ArgumentParser(description='Design panel')
    parser.add_argument('project', nargs='?', default='', help='project JSON to open')
    args = parser.parse_args()
    # Step 29 (B2): default surface format with 4x MSAA, installed BEFORE
    # the QApplication exists so every window (incl. the shape canvas) gets
    # antialiasing — the repo-wide CurveRenderer removal hands antialiasing
    # back to the default GeometryRenderer + MSAA path.
    from PySide6.QtGui import QSurfaceFormat
    fmt = QSurfaceFormat()
    fmt.setSamples(4)
    QSurfaceFormat.setDefaultFormat(fmt)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setOrganizationName('Design')
    app.setApplicationName('Design Editor')
    app.setQuitOnLastWindowClosed(False)
    engine, backend, window = create_window(initial_project=args.project)
    window.finished.connect(app.quit)
    result = app.exec()
    backend.shutdown()
    return result


if __name__ == '__main__':
    sys.exit(main())
