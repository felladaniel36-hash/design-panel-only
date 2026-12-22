"""Step 24 regression pins: VSD slot arity, Crop selection wipe, Text click.

VSD: Step 16's knife deletion stranded knife's 1-arg ``@Slot(str, result=str)``
above ``def segments(self, scene, gesture)`` — PySide then exposed a 1-arg
slot, so the QML 2-arg call (Panel.qml segmentQuery) raised ``TypeError:
CanvasController.segments() missing 1 required positional argument: 'gesture'``
on every hover. The pin: the meta-object must advertise
``segments(QString,QString)`` (pre-fix: ``indexOfMethod`` returns -1 and
``QMetaObject.invokeMethod`` raises), plus a direct 2-string call returning str.

Crop (Sequence A/B): an untyped Text drag opens a newTextSession; the next
``finishTextEdit`` (tool switch or press) discards it and ``restore()`` wipes
the selection. Pre-fix the discard branch then *assigned* ``selectedShape=-1``
unconditionally, clobbering a live selection — switching Text→Crop left no
selection, so the crop frame never appeared and the crop drag was a no-op.
Post-fix the user's selection survives unless the discarded text node is
part of it, and no dangling index ever survives ``restore()``.

Text: click-to-create was restored (Step 24) — shapes stay 3 px-gated.

Run with ``QT_QPA_PLATFORM=offscreen pytest`` (set here too).
"""
import json
import os
import re
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

pytest.importorskip('PySide6')

from PySide6.QtCore import (Q_ARG, QCoreApplication, QEvent, QMetaObject,  # noqa: E402
                            Q_RETURN_ARG, QPointF, Qt)
from PySide6.QtGui import QMouseEvent  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PANEL_QML = ROOT / 'design_editor' / 'Panel.qml'
CONTROLLER_PY = ROOT / 'design_editor' / 'canvas_controller.py'


# ---------------------------------------------------------------- helpers
def _pump(n=15):
    for _ in range(n):
        QCoreApplication.processEvents()


def _boot():
    from design_editor import create_window
    engine, backend, window = create_window(show_setup=False)
    window.show()
    _pump(25)
    window.setProperty('layoutMode', 'Web')
    _pump(5)
    return engine, backend, window


def _walk(item):
    for child in item.childItems():
        yield child
        yield from _walk(child)


def _find_pointer(window):
    for obj in _walk(window.contentItem()):
        try:
            if (obj.metaObject().indexOfProperty('activeBox') >= 0
                    and obj.metaObject().indexOfProperty('marqueeStart') >= 0):
                return obj
        except Exception:
            continue
    raise AssertionError('main pointer MouseArea not found')


def _find_named(window, name):
    for obj in _walk(window.contentItem()):
        try:
            if obj.property('objectName') == name:
                return obj
        except Exception:
            continue
    return None


def _eval(engine, window, expr):
    """Evaluate a panel-scope expression. PySide returns (value, hasError)."""
    from PySide6.QtQml import QQmlExpression
    e = QQmlExpression(engine.rootContext(), window, expr)
    res = e.evaluate()
    if isinstance(res, tuple):
        value, failed = res
        assert not failed and not e.hasError(), \
            f'{expr}: {e.error().toString() if e.hasError() else "eval failed"}'
        return value
    assert not e.hasError(), f'{expr}: {e.error().toString()}'
    return res


def _nodes(window):
    """panel.nodes() via meta dispatch → list of node dicts."""
    ret = QMetaObject.invokeMethod(window, 'nodes', Q_RETURN_ARG('QVariant'))
    value = ret.toVariant() if hasattr(ret, 'toVariant') else ret
    return list(value or [])


def _count(window):
    return len(_nodes(window))


def _send(window, etype, pos, button, buttons):
    QCoreApplication.sendEvent(window, QMouseEvent(
        etype, QPointF(pos), QPointF(pos), button, buttons, Qt.NoModifier))


def _center(pointer):
    p = pointer.mapToScene(QPointF(pointer.property('width') / 2,
                                   pointer.property('height') / 2))
    return QPointF(p)


def _press_move_release(window, start, end, steps=6):
    _send(window, QEvent.Type.MouseButtonPress, start,
          Qt.LeftButton, Qt.LeftButton)
    _pump(4)
    for t in range(1, steps + 1):
        f = t / steps
        pos = QPointF(start.x() + (end.x() - start.x()) * f,
                      start.y() + (end.y() - start.y()) * f)
        _send(window, QEvent.Type.MouseMove, pos, Qt.NoButton, Qt.LeftButton)
        _pump(3)
    _send(window, QEvent.Type.MouseButtonRelease, end,
          Qt.LeftButton, Qt.NoButton)
    _pump(8)


def _add_pill(window):
    pts = [[0.45, 0.30], [0.70, 0.30], [0.70, 0.70], [0.45, 0.70]]
    QMetaObject.invokeMethod(window, 'addPath',
                             Q_ARG('QVariant', pts),
                             Q_ARG('QVariant', True),
                             Q_ARG('QVariant', None))
    _pump(8)
    window.setProperty('selection', [0])
    window.setProperty('selectedShape', 0)
    _pump(4)


# ---------------------------------------------------------------- VSD
def test_vsd_segments_slot_signature_matches_qml_call(qapp):
    """The meta-object must expose segments(QString,QString) — the arity the
    QML call site (Panel.qml pickController.segments(scene, request)) uses.
    Pre-fix the stranded knife decorator registered segments(QString) only:
    indexOfMethod returned -1 and invokeMethod raised RuntimeError."""
    from design_editor.canvas_controller import CanvasController
    c = CanvasController()
    meta = c.metaObject()
    assert meta.indexOfMethod('segments(QString,QString)') >= 0, (
        'segments is not registered as a 2-string slot — the @Slot decorator '
        'above def segments(self, scene, gesture) has the wrong arity')

    scene = json.dumps({'objects': [], 'between_nodes': False})
    gesture = json.dumps({'point': [10.0, 10.0], 'tolerance': 7,
                          'apply': False})
    out = c.segments(scene, gesture)          # direct 2-string call → str
    assert isinstance(out, str)
    assert json.loads(out) == {'paths': [], 'edits': [], 'targets': []}

    # Meta dispatch is what QML performs; pre-fix this raised RuntimeError.
    # PySide returns the slot's result directly when a return arg is given.
    ret = Q_RETURN_ARG(str)
    result = QMetaObject.invokeMethod(c, 'segments', ret,
                                      Q_ARG(str, scene), Q_ARG(str, gesture))
    assert isinstance(result, str)
    assert json.loads(result) == {'paths': [], 'edits': [], 'targets': []}


def test_vsd_segments_decorator_source_integrity(qapp):
    """Source pin: @Slot(str, str, result=str) immediately precedes
    def segments(self, scene, gesture) — no stray 1-arg decorator."""
    src = CONTROLLER_PY.read_text(encoding='utf-8')
    assert re.search(
        r'@Slot\(str, str, result=str\)\s*\n\s*def segments\(self, scene, gesture\):',
        src), 'segments lost its 2-string @Slot decorator'
    # The knife-era 1-arg decorator must not sit directly above segments.
    assert not re.search(
        r'@Slot\(str, result=str\)\s*\n\s*def segments\(', src)


# ---------------------------------------------------------------- Crop
def test_crop_sequence_a_text_session_keeps_live_selection(qapp):
    """Sequence A (Step-23 repro): text-drag (type nothing) → reselect the
    pill → switch to Crop. The empty-text discard must NOT clobber the live
    selection: selectedShape stays on the pill, the crop frame shows, and a
    crop drag sets pendingCrop. Pre-fix the discard branch assigned
    selectedShape=-1 and the whole sequence went inert."""
    engine, backend, window = _boot()
    try:
        _add_pill(window)
        pointer = _find_pointer(window)
        c = _center(pointer)

        # 1) Text drag on empty canvas: node + empty edit session.
        window.setProperty('tool', 'Text')
        _pump(4)
        assert _eval(engine, window, 'editingTextUid') == ''
        _press_move_release(window, c, c + QPointF(60, 40))
        assert _count(window) == 2, 'text node missing'
        assert _eval(engine, window, 'editingTextUid') != '', \
            'edit session missing'

        # 2) User reselects the pill while the text session is open.
        window.setProperty('selection', [0])
        window.setProperty('selectedShape', 0)
        _pump(4)
        assert _eval(engine, window, 'selectedShape') == 0

        # 3) Switch to Crop → onToolChanged runs finishTextEdit (discard).
        window.setProperty('tool', 'Crop')
        _pump(8)
        assert _eval(engine, window, 'editingTextUid') == '', \
            'session not finished'
        assert _eval(engine, window, 'selectedShape') == 0, (
            'selection clobbered by the text-session discard')
        assert _eval(engine, window, 'JSON.stringify(selection)') == '[0]'
        assert _count(window) == 1, 'empty text not discarded'

        # Frame must be up for the live selection.
        frame = _find_named(window, 'crop-frame')
        assert frame is not None, 'crop-frame missing'
        assert frame.property('visible') is True, 'crop frame not visible'

        # 4) Crop drag sets pendingCrop.
        _press_move_release(window, c + QPointF(-50, -30),
                            c + QPointF(50, 40))
        assert _eval(engine, window, 'pendingCrop !== null'), (
            'crop drag did not set pendingCrop')
        assert 0 <= _eval(engine, window, 'pendingCrop.sx') <= 1
    finally:
        window.close()
        backend.shutdown()


def test_crop_sequence_b_discard_repoints_no_dangling_index(qapp):
    """Sequence B: the discarded text node IS in the current selection —
    it must be dropped and the selection repointed/cleared with no dangling
    index (a selection like [1] after the node is gone would be dangling)."""
    engine, backend, window = _boot()
    try:
        _add_pill(window)
        pointer = _find_pointer(window)
        c = _center(pointer)

        # Text drag with the text node becoming the current selection.
        window.setProperty('tool', 'Text')
        _pump(4)
        _press_move_release(window, c, c + QPointF(60, 40))
        assert _eval(engine, window, 'JSON.stringify(selection)') == '[1]'
        assert _eval(engine, window, 'selectedShape') == 1

        # Discard via tool switch: text node is current → cleared, no dangling.
        window.setProperty('tool', 'Select')
        _pump(8)
        assert _count(window) == 1, 'text not discarded'
        assert _eval(engine, window, 'JSON.stringify(selection)') == '[]'
        assert _eval(engine, window, 'selectedShape') == -1

        # Repoint case: selection [0, text] → text dropped, pill kept.
        window.setProperty('tool', 'Text')
        _pump(4)
        _press_move_release(window, c + QPointF(80, 0), c + QPointF(140, 40))
        assert _count(window) == 2
        window.setProperty('selection', [0, 1])
        window.setProperty('selectedShape', 1)
        _pump(4)
        window.setProperty('tool', 'Select')
        _pump(8)
        assert _count(window) == 1
        assert _eval(engine, window, 'JSON.stringify(selection)') == '[0]', (
            'live selection not preserved after discard')
        assert _eval(engine, window, 'selectedShape') == 0
    finally:
        window.close()
        backend.shutdown()


# ---------------------------------------------------------------- Text
def text_click_drag_behavior(qapp):
    """Behavioral pin shared with test_step18_guards (R6 update):
    Text click spawns an auto-width node, Text drag ≥3 px creates a sized
    box, and neither path leaves an undo-entry anomaly (record only on a
    persisted finish; discard records nothing)."""
    engine, backend, window = _boot()
    try:
        pointer = _find_pointer(window)
        c = _center(pointer)
        count0 = _count(window)
        past0 = _eval(engine, window, 'past.length')
        serial0 = _eval(engine, window, 'serial')

        window.setProperty('tool', 'Text')
        _pump(4)

        # Click (zero-delta release): spawns auto-width text at the point.
        _press_move_release(window, c, c)
        assert _count(window) == count0 + 1, (
            'Text click did not spawn a node')
        assert _eval(engine, window, 'serial') == serial0 + 1
        assert _nodes(window)[-1]['autoText'] is True, (
            'click spawn must be auto-width (no box)')
        assert _eval(engine, window, 'past.length') == past0, (
            'click spawn pushed an undo entry before finish')

        # Persist the clicked text so finish records exactly one entry.
        uid = _eval(engine, window, 'editingTextUid')
        assert uid, 'click must open a text edit session'
        QMetaObject.invokeMethod(window, 'previewTextEdit',
                                 Q_ARG('QVariant', uid),
                                 Q_ARG('QVariant', 'Hello'))
        _pump(4)
        assert _nodes(window)[-1]['caption'] == 'Hello'
        window.setProperty('tool', 'Select')     # finishTextEdit → record
        _pump(8)
        assert _count(window) == count0 + 1
        assert _eval(engine, window, 'past.length') == past0 + 1, (
            'persisted finish must record exactly one undo entry')

        # Undo removes the node and pops exactly the one entry.
        QMetaObject.invokeMethod(window, 'undo')
        _pump(8)
        assert _count(window) == count0
        assert _eval(engine, window, 'past.length') == past0

        # Drag ≥3 px: sized box (autoText false), deferred record, and the
        # empty-session discard must not push an undo entry.
        window.setProperty('tool', 'Text')
        _pump(4)
        _press_move_release(window, c, c + QPointF(60, 40))
        assert _count(window) == count0 + 1, (
            'Text drag did not create a node')
        assert _nodes(window)[-1]['autoText'] is False, (
            'drag spawn must carry the drag box')
        assert _eval(engine, window, 'past.length') == past0, (
            'drag spawn pushed an undo entry before finish')
        window.setProperty('tool', 'Select')     # empty session → discard
        _pump(8)
        assert _count(window) == count0, (
            'empty drag-spawned text should be discarded')
        assert _eval(engine, window, 'past.length') == past0, (
            'discard must not push an undo entry')
    finally:
        window.close()
        backend.shutdown()


def test_text_click_spawns_and_drag_creates_sized_box(qapp):
    text_click_drag_behavior(qapp)
