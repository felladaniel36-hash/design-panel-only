"""Open the standalone Design editor."""
import argparse
import sys


def main():
    from PySide6.QtWidgets import QApplication
    from . import create_window

    parser = argparse.ArgumentParser(description='Design panel')
    parser.add_argument('project', nargs='?', default='', help='project JSON to open')
    args = parser.parse_args()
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
