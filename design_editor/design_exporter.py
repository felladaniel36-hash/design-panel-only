"""Qt boundary for exports and project I/O.

The pure rendering lives in ``export_design`` and ``stack_export``; this module
only adapts them to QML slots. Keeping the slots here means the renderers stay
importable and testable without a Qt event loop.
"""
import json
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Slot

from . import project_io
from . import wireframe_handoff as wire


class DesignExporter(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._project_dir = None

    @Slot(str, QUrl, result=str)
    def saveProject(self, data, destination):
        """Normalize, validate and atomically write a project file."""
        try:
            payload = json.loads(data)
        except ValueError as exc:
            return f'Project save failed: corrupt payload ({exc})'
        try:
            path = Path(destination.toLocalFile())
            project_io.save_project(payload, path)
            self._project_dir = path.parent
        except project_io.ProjectIOError as exc:
            return f'Project save failed: {exc}'
        return ''

    @Slot(QUrl, result=str)
    def openProject(self, source):
        """Read, migrate and validate a project file.

        Returns ``{'doc', 'warnings'}`` on success or ``{'error', 'errorType'}``
        so the UI can tell an unsupported newer schema from a corrupt file.
        """
        try:
            path = Path(source.toLocalFile())
            doc, warnings = project_io.load_project(path)
            self._project_dir = path.parent
            return json.dumps({'doc': doc, 'warnings': warnings})
        except project_io.UnsupportedSchemaError as exc:
            return json.dumps({'error': str(exc), 'errorType': 'unsupported-schema'})
        except project_io.ProjectIOError as exc:
            return json.dumps({'error': str(exc), 'errorType': 'project-io'})

    @Slot(str, str, QUrl, result=str)
    def saveHandoff(self, title, data, destination):
        try:
            Path(destination.toLocalFile()).write_text(wire.report(title,json.loads(data)),encoding='utf-8')
            return 'Developer handoff exported'
        except (OSError,ValueError,TypeError) as exc:
            return f'Handoff export failed: {exc}'

    @Slot(str, str, QUrl, result=str)
    def saveSource(self, title, data, destination):
        """Write the design as separate source files in the project's tech stack."""
        try:
            from . import stack_export
            design = json.loads(data)
            written = stack_export.write_folder(Path(destination.toLocalFile()), title, design,
                                                project_dir=design.get('projectDirectory') or self._project_dir)
            return f'Source code exported · {written} files'
        except (OSError, ValueError, TypeError, KeyError, ImportError) as exc:
            return f'Source export failed: {exc}'
