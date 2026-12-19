"""Offscreen QML smoke test: the app must load and open a project warning-free.

The Step 2 verification gate is ``pytest`` plus an offscreen QML smoke that
*fails on any warning*. Qt warnings (binding loops, undefined roles, failed
assigns) are captured through ``qt.messageHandler`` and asserted empty.

Run with ``QT_QPA_PLATFORM=offscreen pytest`` (the offscreen platform is set
here too, so a bare ``pytest`` works).
"""

from PySide6.QtCore import Q_ARG, QMetaObject
import os
import sys

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import json

import pytest

pytest.importorskip('PySide6')

from PySide6.QtCore import QtMsgType, qInstallMessageHandler  # noqa: E402


class _Warnings:
    def __init__(self):
        self.messages = []


@pytest.fixture()
def qml_warnings(qapp):
    """Capture Qt warning/critical output for the duration of a test."""
    captured = _Warnings()

    def handler(mode, context, message):
        if mode in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg,
                    QtMsgType.QtFatalMsg):
            captured.messages.append(f'{mode}: {message}')

    qInstallMessageHandler(handler)
    try:
        yield captured
    finally:
        qInstallMessageHandler(None)


def _startup_warnings():
    """Warnings emitted before a handler can be installed (import-time)."""
    return []


def _assert_no_warnings(captured, context):
    """The gate fails on *any* Qt warning, not just binding loops."""
    assert not captured.messages, (
        f'QML warnings while {context}:\n' + '\n'.join(captured.messages))


def test_panel_loads_without_warnings(qml_warnings):
    from design_editor import create_window
    engine, backend, window = create_window(show_setup=False)
    try:
        assert window is not None
        assert window.property('projectName') is not None
        _assert_no_warnings(qml_warnings, 'loading the panel')
    finally:
        window.close()
        backend.shutdown()


def test_setup_dialog_loads_warning_free(qml_warnings):
    """The approval gate must render without QML warnings."""
    from design_editor import create_window
    engine, backend, window = create_window(show_setup=True)
    try:
        dialog = window.findChild(object, 'setupDialog')
        assert dialog is not None
        # The extracted component must be wired to its owning window and must
        # drive the approval gate through the stackApproval bridge.
        assert dialog.property('panel') is window
        assert dialog.property('approval') is not None
        # A partial stack must be refused; the full triad must be approved.
        QMetaObject.invokeMethod(dialog, 'toggle', Q_ARG('QVariant', 'HTML'))
        assert json.loads(dialog.property('approvalJson')).get('approved') is False
        for tech in ('CSS', 'JavaScript'):
            QMetaObject.invokeMethod(dialog, 'toggle', Q_ARG('QVariant', tech))
        approval = json.loads(dialog.property('approvalJson'))
        assert approval.get('approved') is True, approval
        # Fill-missing-defaults on an incomplete selection must reach approval.
        QMetaObject.invokeMethod(dialog, 'toggle', Q_ARG('QVariant', 'JavaScript'))
        assert json.loads(dialog.property('approvalJson')).get('approved') is False
        QMetaObject.invokeMethod(dialog, 'fillMissingDefaults')
        assert json.loads(dialog.property('approvalJson')).get('approved') is True
        _assert_no_warnings(qml_warnings, 'opening the setup dialog')
    finally:
        window.close()
        backend.shutdown()


def test_project_open_has_no_binding_loop(qml_warnings, tmp_path):
    """Regression: opening a project used to raise an itemModel binding loop."""
    from design_editor import project_io, create_window

    doc = {
        'schema_version': 2,
        'project': {'name': 'Demo', 'stack': 'HTML + CSS + JavaScript',
                    'mode': 'Web app', 'height': 810},
        'pages': [{'id': 'p1', 'name': 'Home', 'width': 1440, 'height': 810,
                   'nodes': [{'uid': 'n1', 'kind': 'Text', 'label': 'Heading',
                              'sx': 0.0, 'sy': 0.0, 'sw': 0.5, 'sh': 0.2}]}],
        'assets': [], 'activePageId': 'p1', 'serial': 1, 'pageSerial': 1,
    }
    path = tmp_path / 'demo.json'
    project_io.save_project(doc, path)

    engine, backend, window = create_window(initial_project=str(path),
                                            show_setup=False)
    try:
        assert window.property('projectName') == 'Demo'
        _assert_no_warnings(qml_warnings, 'opening a project')
    finally:
        window.close()
        backend.shutdown()


def test_extracted_dimension_dialogs_wired_and_warning_free(qml_warnings):
    """PageHeightDialog and RotationDialog are extracted components: their
    required properties must be bound and open/close must be warning-free."""
    from design_editor import create_window
    engine, backend, window = create_window(show_setup=False)
    try:
        for name in ('pageHeightDialog', 'rotationDialog', 'pageDialog', 'pageRenameDialog',
                     'projectSave', 'projectOpen', 'handoffExport', 'sourceFolderDialog'):
            dialog = window.findChild(object, name)
            assert dialog is not None, name
            assert dialog.property('panel') is window, name
            dialog.open()
            dialog.close()
        assert window.findChild(object, 'rotationDialog').property('shapes') is not None
        menubar = window.findChild(object, 'editorMenuBar')
        assert menubar is not None and menubar.property('panel') is window
        for dialog_id in ('setup', 'projectOpen', 'projectSave', 'sourceFolderDialog', 'handoffExport'):
            assert menubar.property(dialog_id) is not None, dialog_id
        _assert_no_warnings(qml_warnings, 'opening the dimension dialogs')
    finally:
        window.close()
        backend.shutdown()


def test_setup_dialog_technology_list_is_usable(qml_warnings):
    """The technology list must keep a usable height in the create-project dialog.

    Regression: the dialog was 440 px tall with no scrolling, so the list was
    squeezed to a sliver and the technologies could not be seen.
    """
    from design_editor import create_window
    engine, backend, window = create_window(show_setup=True)
    try:
        dialog = window.findChild(object, 'setupDialog')
        technologies = window.findChild(object, 'technologyList')
        assert dialog is not None and technologies is not None
        dialog.open()
        from PySide6.QtCore import QCoreApplication
        for _ in range(3):
            QCoreApplication.processEvents()
        assert dialog.property('height') >= 560, dialog.property('height')
        assert technologies.property('height') >= 160, technologies.property('height')
        _assert_no_warnings(qml_warnings, 'laying out the setup dialog')
    finally:
        window.close()
        backend.shutdown()


def test_redo_shortcuts_mirror_undo(qml_warnings, qapp):
    """Ctrl+Y and Ctrl+Shift+Z redo the last undone edit, like the Redo button."""
    from PySide6.QtCore import QCoreApplication, Qt
    from PySide6.QtTest import QTest
    from design_editor import create_window
    engine, backend, window = create_window(show_setup=False)
    try:
        window.setProperty('layoutMode', 'Web app')
        window.show()
        window.requestActivate()
        for _ in range(5):
            QCoreApplication.processEvents()
        window.setFramePreset(375)
        QMetaObject.invokeMethod(window, 'undo')
        assert window.property('framePreset') == 0
        QTest.keySequence(window, Qt.Modifier.CTRL | Qt.Key.Key_Y)
        for _ in range(3):
            QCoreApplication.processEvents()
        assert window.property('framePreset') == 375
        QMetaObject.invokeMethod(window, 'undo')
        assert window.property('framePreset') == 0
        QTest.keySequence(window, Qt.Modifier.CTRL | Qt.Modifier.SHIFT | Qt.Key.Key_Z)
        for _ in range(3):
            QCoreApplication.processEvents()
        assert window.property('framePreset') == 375
        _assert_no_warnings(qml_warnings, 'using redo shortcuts')
    finally:
        window.close()
        backend.shutdown()
