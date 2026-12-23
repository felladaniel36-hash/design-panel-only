"""Step 30 (B2 crop): the crop target resolves on press — no Pick-first.

Report repro (pre-fix): fresh boot, no selection, Crop tool, drag a box
over a shape, release -> selectedShape stayed -1, the release gate
(``tool==="Crop" && activeBox && selectedShape>=0``) failed, pendingCrop
stayed null, the frame vanished and the Apply button stayed disabled.

Fix: a Crop press hit-tests the cursor topmost with the SAME bbox loop
the B3 Shape hit-switch uses and switches ``selectedShape``/``selection``
to it BEFORE the drag begins — you crop what you press over. Press on
empty space keeps any existing selection (unchanged behaviour); press on
empty space with no selection stays targetless (non-crashing; the release
gate itself is untouched — it now passes because the press resolved the
target).

Coverage: no-selection crop drag -> target resolved -> pendingCrop ->
Apply enabled -> Return applies -> pixels clip (blue-out to 0 outside the
crop); press-on-other-shape switches the target; press-on-empty keeps the
selection; press-on-empty-without-selection stays targetless; source pins
for the hit-switch and the unchanged release gate. Step-24 Sequence A/B,
Step-26 I2 and R10 chrome run green in the full battery.

Run with ``QT_QPA_PLATFORM=offscreen pytest`` (set here too).
"""
import os
from pathlib import Path

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
pytest.importorskip('PySide6')

from PySide6.QtCore import (Q_ARG, QEvent, QMetaObject, Q_RETURN_ARG,  # noqa: E402
                            QPointF, QCoreApplication, Qt)
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PANEL_QML = ROOT / 'design_editor' / 'Panel.qml'


class _Warnings:
    def __init__(self):
        self.messages = []


@pytest.fixture()
def qml_warnings(qapp):
    """Capture QML warning/critical messages (same contract as R4)."""
    from PySide6.QtCore import QtMsgType, qInstallMessageHandler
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


def _pump(n=15):
    for _ in range(n):
        QCoreApplication.processEvents()


@pytest.fixture(scope='module')
def win(qapp):
    from design_editor import create_window
    engine, backend, window = create_window(show_setup=False)
    window.show()
    _pump(25)
    window.setProperty('layoutMode', 'Web')
    _pump(5)
    yield window
    window.hide()
    window.deleteLater()
    _pump(3)


def _walk(item):
    out, stack = [], [item]
    while stack:
        cur = stack.pop()
        out.append(cur)
        for child in getattr(cur, 'childItems', lambda: [])():
            stack.append(child)
    return out


def _send(window, etype, pos, button, buttons, modifiers=Qt.NoModifier):
    QCoreApplication.sendEvent(window, QMouseEvent(
        etype, QPointF(pos), QPointF(pos), button, buttons, modifiers))


def _nodes(window):
    ret = QMetaObject.invokeMethod(window, 'nodes', Q_RETURN_ARG('QVariant'))
    value = ret.toVariant() if hasattr(ret, 'toVariant') else ret
    return list(value or [])


def _spawn_rect(window, x, y, dx=140, dy=70):
    """R6 press-drag Rectangle spawn (node is last)."""
    window.setProperty('tool', 'Rectangle')
    _pump(4)
    c = QPointF(x, y)
    _send(window, QEvent.Type.MouseButtonPress, c,
          Qt.LeftButton, Qt.LeftButton)
    _pump(3)
    for k in range(1, 7):
        _send(window, QEvent.Type.MouseMove,
              QPointF(c.x() + dx * k / 6, c.y() + dy * k / 6),
              Qt.NoButton, Qt.LeftButton)
        _pump(2)
    _send(window, QEvent.Type.MouseButtonRelease,
          QPointF(c.x() + dx, c.y() + dy), Qt.LeftButton, Qt.NoButton)
    _pump(6)


def _crop_drag(window, px, py, dx=90, dy=50):
    """Crop-tool press-drag-release starting at window point (px, py)."""
    window.setProperty('tool', 'Crop')
    _pump(4)
    c = QPointF(px, py)
    _send(window, QEvent.Type.MouseButtonPress, c,
          Qt.LeftButton, Qt.LeftButton)
    _pump(3)
    for k in range(1, 7):
        _send(window, QEvent.Type.MouseMove,
              QPointF(c.x() + dx * k / 6, c.y() + dy * k / 6),
              Qt.NoButton, Qt.LeftButton)
        _pump(2)
    _send(window, QEvent.Type.MouseButtonRelease,
          QPointF(c.x() + dx, c.y() + dy), Qt.LeftButton, Qt.NoButton)
    _pump(6)


def _pending(window):
    """pendingCrop as a dict, or None when the gate dropped the gesture."""
    v = window.property('pendingCrop')
    if v is None:
        return None
    if hasattr(v, 'toVariant'):
        v = v.toVariant()
    if isinstance(v, dict):
        return v
    return v or None  # QJSValue of null -> falsy variant


def _apply_button(window):
    for o in _walk(window.contentItem()):
        try:
            if o.property('text') == 'Apply crop':
                return o
        except RuntimeError:
            continue
    return None


def _return_shortcut(window):
    """The QML Shortcut bound to sequence 'Return' (applyCrop)."""
    for obj in window.findChildren(object):
        try:
            if 'Shortcut' in obj.metaObject().className() and \
                    str(obj.property('sequence')) == 'Return':
                return obj
        except RuntimeError:
            continue
    return None


def _find_vsi(window):
    for o in _walk(window.contentItem()):
        try:
            if 'VectorShapeItem' in o.metaObject().className():
                return o
        except RuntimeError:
            continue
    return None


def _blue_in(image, x0, y0, x1, y1, tol=14):
    """Count pixels close to #3355ff inside the window-space rect."""
    count = 0
    for y in range(max(0, int(y0)), min(image.height(), int(y1))):
        for x in range(max(0, int(x0)), min(image.width(), int(x1))):
            c = image.pixelColor(x, y)
            if (abs(c.red() - 0x33) <= tol and
                    abs(c.green() - 0x55) <= tol and
                    abs(c.blue() - 0xff) <= tol):
                count += 1
    return count


def _fill_blue(window, idx):
    QMetaObject.invokeMethod(window, 'applySwatch',
                             Q_ARG('QVariant', '#3355ff'),
                             Q_ARG('QVariant', False))  # fill branch
    _pump(4)


def _style(window, idx):
    vsi = _find_vsi(window)
    assert vsi is not None, 'no VectorShapeItem'
    style = vsi.property('styleData')
    return style.toVariant() if hasattr(style, 'toVariant') else style


# ---------------------------------------------------------------- tests

def test_crop_without_pick_first_applies_and_clips(win, qml_warnings):
    """The report case: no selection -> crop drag over the shape ->
    target resolved on press -> pendingCrop -> Apply enabled -> Return
    applies -> pixels outside the crop are clipped (blue-out to 0)."""
    _spawn_rect(win, 300, 400)
    idx = len(_nodes(win)) - 1
    _fill_blue(win, idx)
    win.setProperty('selectedShape', -1)
    win.setProperty('selection', [])
    _pump(3)
    assert win.property('selectedShape') == -1, 'test needs no selection'

    _crop_drag(win, 330, 420)
    sel = win.property('selectedShape')
    assert sel == idx, (
        f'Crop press did not resolve the target: selectedShape={sel} '
        '(pre-fix: press did nothing, release gate dropped the gesture)')
    box = _pending(win)
    assert box, f'pendingCrop not set after drag: {box!r}'
    btn = _apply_button(win)
    assert btn is not None, 'Apply crop button missing'
    assert btn.property('enabled') is True, 'Apply disabled with pendingCrop'

    # geometry of the clip, derived from the gesture box + node box
    n = _nodes(win)[idx]
    clip_l = max(0.0, (box['sx'] - n['sx']) / n['sw'])
    assert clip_l > 0, 'crop box must leave a left strip to prove clipping'
    vsi = _find_vsi(window=win)
    sx0 = vsi.mapToScene(QPointF(0, 0)).x()
    sy0 = vsi.mapToScene(QPointF(0, 0)).y()
    sw = vsi.width()
    sh = vsi.height()
    strip = (sx0 - 2, sy0 + 4, sx0 + clip_l * sw - 2, sy0 + sh - 4)
    kept = (sx0 + clip_l * sw + 6, sy0 + 4, sx0 + sw - 4, sy0 + sh - 4)
    image = win.grabWindow()
    blue_pre_strip = _blue_in(image, *strip)
    blue_pre_kept = _blue_in(image, *kept)
    assert blue_pre_strip > 30, f'left strip not blue before crop: {blue_pre_strip}'
    assert blue_pre_kept > 100, f'kept region not blue before crop: {blue_pre_kept}'

    # Return applies (the real shortcut, enabled exactly as wired)
    sc = _return_shortcut(win)
    assert sc is not None, 'Return Shortcut not found'
    assert sc.property('enabled') is True, 'Return shortcut not enabled'
    QTest.keyClick(win, Qt.Key_Return)
    _pump(8)
    assert _pending(win) is None, 'Return did not clear pendingCrop'

    style = _style(win, idx)
    assert style.get('clipL'), 'applyCrop did not set clipL'
    image = win.grabWindow()
    assert _blue_in(image, *strip) == 0, 'pixels outside crop not clipped (blue left)'
    assert _blue_in(image, *kept) > 100, 'kept region lost its paint'
    assert not qml_warnings.messages, qml_warnings.messages


def test_crop_press_on_other_shape_switches_target(win, qml_warnings):
    """Crop press lands on shape A while B is selected -> you crop what
    you press over: selection switches to A before the drag."""
    _spawn_rect(win, 140, 220)
    a = len(_nodes(win)) - 1
    _spawn_rect(win, 450, 220)
    b = len(_nodes(win)) - 1
    assert a != b
    win.setProperty('selectedShape', b)
    win.setProperty('selection', [b])
    _pump(3)

    _crop_drag(win, 175, 245)  # inside A
    assert win.property('selectedShape') == a, (
        f'press on A did not switch target from B: {win.property("selectedShape")}')
    sel = win.property('selection')
    if hasattr(sel, 'toVariant'):
        sel = sel.toVariant()
    assert list(sel) == [a]
    box = _pending(win)
    assert box, 'pendingCrop not set after switched drag'
    btn = _apply_button(win)
    assert btn is not None and btn.property('enabled') is True

    sc = _return_shortcut(win)
    assert sc is not None, 'Return Shortcut not found'
    assert sc.property('enabled') is True, 'Return shortcut not enabled'
    QTest.keyClick(win, Qt.Key_Return)
    _pump(8)
    assert _nodes(win)[a].get('clipL'), 'A was not cropped'
    assert not _nodes(win)[b].get('clipL'), 'B must stay uncropped'
    assert not qml_warnings.messages, qml_warnings.messages


def test_crop_press_empty_keeps_existing_selection(win, qml_warnings):
    """Press on empty space + an existing selection = current behaviour:
    the gesture still crops the current selection."""
    _spawn_rect(win, 140, 380)
    idx = len(_nodes(win)) - 1
    win.setProperty('selectedShape', idx)
    win.setProperty('selection', [idx])
    _pump(3)

    _crop_drag(win, 550, 400)  # empty canvas, far from any shape
    assert win.property('selectedShape') == idx, 'empty press cleared selection'
    box = _pending(win)
    assert box, 'empty press with selection must keep the crop gesture'
    btn = _apply_button(win)
    # Step 38c (D1): the gesture box is far from the node, so no selected
    # node would actually crop — Apply is disabled and the status hint posts
    # (pre-D1 this was an enabled silent no-op).
    assert btn is not None and btn.property('enabled') is False
    assert 'no selected object can be cropped' in str(win.property('exportMessage'))
    assert not qml_warnings.messages, qml_warnings.messages


def test_crop_press_empty_without_selection_stays_targetless(win, qml_warnings):
    """Press on empty space with NO selection: non-crashing, targetless —
    the release gate (unchanged) drops the gesture, Apply stays disabled.
    This is the documented UX gap (report carries the recommendation)."""
    _spawn_rect(win, 140, 300)  # a shape exists, but nothing selected
    win.setProperty('selectedShape', -1)
    win.setProperty('selection', [])
    _pump(3)

    _crop_drag(win, 560, 320)  # empty area (shape sits at 140,300)
    assert win.property('selectedShape') == -1, 'unexpected target switch'
    assert _pending(win) is None, 'targetless crop must not set pendingCrop'
    btn = _apply_button(win)
    assert btn is not None and btn.property('enabled') is False
    assert not qml_warnings.messages, qml_warnings.messages


def test_crop_hit_switch_source_pins():
    """Source pins: the Crop-press hit-switch (same topmost bbox loop as
    B3) and the untouched release gate."""
    text = PANEL_QML.read_text(encoding='utf-8')
    crop_branch = text.index('if(tool==="Crop"){')
    pen_return = text.index('if(["Pen","Zoom"].includes(tool))return')
    assert crop_branch < pen_return, 'Crop branch must precede the Pen/Zoom return'
    # topmost bbox loop (B3 helper) inside the Crop branch
    branch = text[crop_branch:pen_return]
    assert 'for(let i=shapes.count-1;i>=0;i--)' in branch, \
        'Crop press missing the B3 topmost bbox loop'
    assert 'if(hit>=0){panel.selectedShape=hit;panel.selection=[hit]' in branch, \
        'Crop press missing the selection switch'
    # release gate unchanged
    assert 'else if(tool==="Crop" && activeBox && panel.selectedShape>=0)' in text, \
        'crop release gate was modified (must stay as-is)'
    # return/escape shortcuts unchanged (Step 38c: the enable flag became
    # the composable guard — the rest of the line is byte-identical)
    assert 'sequence:"Return";enabled:panel.toolKeys&&panel.tool==="Crop"&&panel.cropComposable()' \
        in text, 'Return shortcut changed'
