# -*- coding: utf-8 -*-
"""Step 43 (spec T11) — Zoom tool ± icon modes + fixed-step out-marquee.

Gaps Step-36 GAP #5 + #6, owner rulings applied this session:

* Mode control: when tool==="Zoom" the tool-options strip shows a
  segmented + / − pair (objectNames zoomInMode / zoomOutMode). State =
  one sticky bool ``zoomModeIn`` (default In) — a tool option, not
  gesture state, so it persists across tool switches.
* In mode (default): left-click ×1.25 at cursor (byte-current), marquee
  → zoomToBox fit (byte-current).
* − mode: left-click → one fixed step ×0.8 at the cursor; marquee →
  the blue box draws as today, on release → one step ×0.8 anchored at
  the viewport center (the box carries no size information — canvas
  stays centered), then the box clears (trailing activeBox=null).
* Right-click / Alt+click = opposite of the active mode. Under default
  (In) that is exactly today's behavior (out) → zero regression.

Tests (stash-proofed — with Panel.qml reverted they fail at the
mode/step assertions):
  1. Zoom active → ± control visible, default = In; hidden otherwise
  2. toggle − → left-click steps ×0.8; toggle back → ×1.25
  3. In-marquee = fit (value-assert against the zoomToBox formula)
  4. −-marquee → ×0.8, viewport-center world point preserved (pan
     compensated), selection intact, box cleared
  5. right-click = opposite of mode: default → ×0.8 (current-behavior
     regression), − mode → ×1.25
  6. selection + sticky mode survive zoom ops and tool handoff (T11)

Note: the suite contains no pre-existing right-click zoom test (grepped
``zoomAt``/``RightButton`` across tests/) — test 5 pins that behavior
now; the right-click handler source itself changed only in its factor.
"""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

pytest.importorskip('PySide6')

from PySide6.QtCore import (QEvent, QMetaObject, Q_RETURN_ARG,  # noqa: E402
                            QCoreApplication, QPointF, Qt)
from PySide6.QtGui import QMouseEvent  # noqa: E402

# Measured canvas geometry (layoutMode Web, default window) — as in 38a.
CX, CY, CW, CH = 41, 188, 606, 341


def P(lx, ly):
    """Canvas-local -> window coordinates."""
    return (CX + lx, CY + ly)


class _Warnings:
    def __init__(self):
        self.messages = []


@pytest.fixture(scope='module')
def win(qapp):
    from design_editor import create_window
    engine, backend, window = create_window(show_setup=False)
    window.show()
    _pump(25)
    window.setProperty('layoutMode', 'Web')
    _pump(5)
    yield window
    window.deleteLater()
    _pump(3)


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


def _send(window, etype, pos, button, buttons, modifiers=Qt.NoModifier):
    p = pos if isinstance(pos, QPointF) else QPointF(*pos)
    QCoreApplication.sendEvent(window, QMouseEvent(
        etype, p, p, button, buttons, modifiers))


def _nodes(window):
    ret = QMetaObject.invokeMethod(window, 'nodes', Q_RETURN_ARG('QVariant'))
    value = ret.toVariant() if hasattr(ret, 'toVariant') else ret
    return list(value or [])


def _walk(item):
    out, stack = [], [item]
    while stack:
        cur = stack.pop()
        out.append(cur)
        for child in getattr(cur, 'childItems', lambda: [])():
            stack.append(child)
    return out


def _click_item(window, item):
    c = item.mapToItem(window.contentItem(), item.width() / 2,
                       item.height() / 2)
    pt = (c.x(), c.y())
    _send(window, QEvent.Type.MouseButtonPress, pt,
          Qt.LeftButton, Qt.LeftButton)
    _pump(2)
    _send(window, QEvent.Type.MouseButtonRelease, pt,
          Qt.LeftButton, Qt.NoButton)
    _pump(6)


def _find_by_name(window, name):
    for o in _walk(window.contentItem()):
        try:
            if o.property('objectName') == name:
                return o
        except RuntimeError:
            continue
    return None


def _mk_rect(window, lx, ly, w, h):
    """R6 press-drag Rectangle spawn at canvas-local coords; returns idx."""
    n0 = len(_nodes(window))
    window.setProperty('tool', 'Rectangle')
    _pump(2)
    p0 = P(lx, ly)
    _send(window, QEvent.Type.MouseButtonPress, p0,
          Qt.LeftButton, Qt.LeftButton)
    _pump(3)
    for k in range(1, 7):
        _send(window, QEvent.Type.MouseMove,
              (p0[0] + w * k / 6, p0[1] + h * k / 6),
              Qt.NoButton, Qt.LeftButton)
        _pump(2)
    _send(window, QEvent.Type.MouseButtonRelease, P(lx + w, ly + h),
          Qt.LeftButton, Qt.NoButton)
    _pump(6)
    ns = _nodes(window)
    assert len(ns) == n0 + 1, f'rectangle spawn failed ({n0}->{len(ns)})'
    return n0


def _zoom(window):
    return float(window.property('zoom'))


def _set_view(window, zoom=1.0, px=0.0, py=0.0):
    window.setProperty('zoom', zoom)
    window.setProperty('panX', px)
    window.setProperty('panY', py)
    _pump(5)


def _view(window):
    return (_zoom(window), float(window.property('panX')),
            float(window.property('panY')))


def _design_item(window):
    """The canvas item: the unique item carrying the pointer's wasSelected prop."""
    for o in _walk(window.contentItem()):
        try:
            if o.property('wasSelected') is not None:
                return o
        except (RuntimeError, AttributeError):
            continue
    raise AssertionError('design/canvas item not found')


def _design_rect(window):
    item = _design_item(window)
    tl = item.mapToItem(window.contentItem(), 0, 0)
    br = item.mapToItem(window.contentItem(), item.width(), item.height())
    return (tl.x(), tl.y(), br.x(), br.y())


def _viewport(window):
    """The design's top ancestor before contentItem — the zoom viewport."""
    content = window.contentItem()
    p = _design_item(window)
    while p.parentItem() is not None and p.parentItem() is not content:
        p = p.parentItem()
    assert p.parentItem() is content, 'viewport walk failed'
    return p


def _pointer(window):
    """The gesture MouseArea carrying activeBox (unique in the tree)."""
    for o in window.findChildren(object):
        try:
            if (o.metaObject().indexOfProperty('activeBox') >= 0
                    and o.metaObject().indexOfProperty('marqueeStart') >= 0):
                return o
        except RuntimeError:
            continue
    raise AssertionError('pointer area not found')


def _click_canvas(window, wx, wy):
    """Left click (press+release, no move) at window coords."""
    _send(window, QEvent.Type.MouseButtonPress, (wx, wy),
          Qt.LeftButton, Qt.LeftButton)
    _pump(3)
    _send(window, QEvent.Type.MouseButtonRelease, (wx, wy),
          Qt.LeftButton, Qt.NoButton)
    _pump(6)


def _drag_canvas(window, p0, p1, steps=6):
    """Press-drag-release between window coords (crosses the move threshold)."""
    _send(window, QEvent.Type.MouseButtonPress, p0,
          Qt.LeftButton, Qt.LeftButton)
    _pump(3)
    for k in range(1, steps + 1):
        _send(window, QEvent.Type.MouseMove,
              (p0[0] + (p1[0] - p0[0]) * k / steps,
               p0[1] + (p1[1] - p0[1]) * k / steps),
              Qt.NoButton, Qt.LeftButton)
        _pump(2)
    _send(window, QEvent.Type.MouseButtonRelease, p1,
          Qt.LeftButton, Qt.NoButton)
    _pump(6)


def _right_click(window, wx, wy):
    _send(window, QEvent.Type.MouseButtonPress, (wx, wy),
          Qt.RightButton, Qt.RightButton)
    _pump(3)
    _send(window, QEvent.Type.MouseButtonRelease, (wx, wy),
          Qt.RightButton, Qt.NoButton)
    _pump(6)


def _mode_buttons(window):
    return (_find_by_name(window, 'zoomInMode'),
            _find_by_name(window, 'zoomOutMode'))


def _set_mode(window, out):
    """Toggle via the actual control (clicks the ± button)."""
    window.setProperty('tool', 'Zoom')
    _pump(4)
    b_in, b_out = _mode_buttons(window)
    assert b_in is not None and b_out is not None, 'mode control missing'
    _click_item(window, b_out if out else b_in)
    _pump(4)
    assert bool(window.property('zoomModeIn')) is (not out), 'mode toggle failed'


# ------------------------------------------------------------------ tests
def test_zoom_mode_control_visible_and_defaults_to_in(win, qml_warnings):
    """T43-1: with the Zoom tool active the ± pair is visible and defaults
    to In; with any other tool it is hidden."""
    win.setProperty('tool', 'Zoom')
    _pump(5)
    b_in, b_out = _mode_buttons(win)
    assert b_in is not None and b_out is not None, 'mode control missing'
    assert b_in.isVisible() and b_out.isVisible(), \
        '± control must be visible while the Zoom tool is active'
    assert bool(win.property('zoomModeIn')) is True, 'default mode is In'
    assert b_in.property('active') is True, 'In button shows active'
    assert b_out.property('active') is False

    win.setProperty('tool', 'Select')
    _pump(5)
    assert not b_in.isVisible() and not b_out.isVisible(), \
        '± control hides with other tools'
    assert not qml_warnings.messages, qml_warnings.messages


def test_click_steps_follow_mode_and_toggle(win, qml_warnings):
    """T43-2: default In click = ×1.25; toggle − → click = ×0.8; toggle
    back → ×1.25 again (factors are exact away from the 0.4/15 clamps)."""
    win.setProperty('tool', 'Zoom')
    _pump(4)
    win.setProperty('zoomModeIn', True)
    _set_view(win, 1.0, 0.0, 0.0)
    _click_canvas(win, *P(300, 150))
    assert _zoom(win) == pytest.approx(1.25, rel=1e-9), \
        f'In-mode click must be ×1.25, got {_zoom(win)}'

    _set_mode(win, out=True)
    _set_view(win, 1.0, 0.0, 0.0)
    _click_canvas(win, *P(300, 150))
    assert _zoom(win) == pytest.approx(0.8, rel=1e-9), \
        f'Out-mode click must be ×0.8, got {_zoom(win)}'

    _set_mode(win, out=False)
    _set_view(win, 1.0, 0.0, 0.0)
    _click_canvas(win, *P(300, 150))
    assert _zoom(win) == pytest.approx(1.25, rel=1e-9), \
        f'back to In-mode click must be ×1.25, got {_zoom(win)}'
    assert not qml_warnings.messages, qml_warnings.messages


def test_in_marquee_fits_value(win, qml_warnings):
    """T43-3 (regression): under default In a marquee fits the box —
    zoom equals the zoomToBox formula's value, not a fixed step."""
    win.setProperty('tool', 'Zoom')
    _pump(4)
    win.setProperty('zoomModeIn', True)
    _set_view(win, 1.0, 0.0, 0.0)

    dx0, dy0, dx1, dy1 = _design_rect(win)
    x0, y0, x1, y1 = P(300, 120)[0], P(300, 120)[1], P(400, 200)[0], P(400, 200)[1]
    sw = abs(x1 - x0) / (dx1 - dx0)
    sh = abs(y1 - y0) / (dy1 - dy0)
    d = _design_item(win)
    vp = _viewport(win)
    ratio = min((vp.width() - 36) / (sw * d.width()),
                (vp.height() - 36) / (sh * d.height()))
    expected = max(0.4, min(15.0, ratio))

    _drag_canvas(win, (x0, y0), (x1, y1))
    got = _zoom(win)
    assert got == pytest.approx(expected, rel=1e-6), \
        f'In-marquee must fit: expected {expected}, got {got}'
    assert got != pytest.approx(0.8, rel=1e-9), 'fit is not the out step'
    assert not qml_warnings.messages, qml_warnings.messages


def test_out_marquee_steps_centered_and_clears(win, qml_warnings):
    """T43-4: − mode marquee → one ×0.8 step anchored at the viewport
    center (world point under the center is preserved by pan
    compensation), selection intact, box cleared."""
    idx = _mk_rect(win, 120, 60, 90, 70)
    win.setProperty('selection', [idx])
    win.setProperty('selectedShape', idx)
    win.setProperty('tool', 'Zoom')
    _pump(4)
    _set_mode(win, out=True)
    _set_view(win, 1.0, 0.0, 0.0)

    vp = _viewport(win)
    cx, cy = vp.width() / 2, vp.height() / 2
    z0, px0, py0 = _view(win)
    world_x0 = (cx - px0) / z0
    world_y0 = (cy - py0) / z0

    _drag_canvas(win, P(300, 120), P(400, 200))

    z1, px1, py1 = _view(win)
    assert z1 == pytest.approx(0.8, rel=1e-9), \
        f'Out-marquee must be one ×0.8 step, got {z1}'
    # viewport-center world point preserved (canvas stays centered)
    assert (cx - px1) / z1 == pytest.approx(world_x0, abs=1e-6), \
        'center world X must be preserved'
    assert (cy - py1) / z1 == pytest.approx(world_y0, abs=1e-6), \
        'center world Y must be preserved'
    # T11: selection intact; box cleared after release
    assert list(win.property('selection')) == [idx], 'selection must survive'
    assert win.property('selectedShape') == idx
    assert _pointer(win).property('activeBox') is None, 'box must be cleared'
    assert not qml_warnings.messages, qml_warnings.messages


def test_right_click_is_opposite_of_mode(win, qml_warnings):
    """T43-5: right-click = opposite of the active mode. Default In →
    ×0.8 (today's behavior, regression); − mode → ×1.25 (the escape)."""
    win.setProperty('tool', 'Zoom')
    _pump(4)
    win.setProperty('zoomModeIn', True)
    _set_view(win, 1.0, 0.0, 0.0)
    _right_click(win, *P(300, 150))
    assert _zoom(win) == pytest.approx(0.8, rel=1e-9), \
        f'default-mode right-click must stay ×0.8 (current behavior), got {_zoom(win)}'

    _set_mode(win, out=True)
    _set_view(win, 1.0, 0.0, 0.0)
    _right_click(win, *P(300, 150))
    assert _zoom(win) == pytest.approx(1.25, rel=1e-9), \
        f'Out-mode right-click must be the opposite (×1.25), got {_zoom(win)}'
    assert not qml_warnings.messages, qml_warnings.messages


def test_selection_and_mode_handoff(win, qml_warnings):
    """T43-6: zoom ops never touch the selection, and the mode is sticky
    across tool switches (tool option, not gesture state)."""
    idx = _mk_rect(win, 200, 90, 80, 60)
    win.setProperty('selection', [idx])
    win.setProperty('selectedShape', idx)
    win.setProperty('tool', 'Zoom')
    _pump(4)
    _set_view(win, 1.0, 0.0, 0.0)

    # zoom ops: In-click, right-click, In-marquee — over empty AND over
    # the shape itself (Zoom press returns before any selection logic).
    _click_canvas(win, *P(300, 250))
    _right_click(win, *P(300, 250))
    _click_canvas(win, *P(240, 120))  # on the spawned rectangle
    assert list(win.property('selection')) == [idx], \
        'zoom clicks must not touch the selection'
    assert win.property('selectedShape') == idx

    # sticky mode across a tool round-trip
    _set_mode(win, out=True)
    win.setProperty('tool', 'Select')
    _pump(5)
    assert list(win.property('selection')) == [idx], \
        'selection survives the tool handoff (T11)'
    win.setProperty('tool', 'Zoom')
    _pump(5)
    assert bool(win.property('zoomModeIn')) is False, \
        'mode must persist across tool switches (sticky tool option)'
    assert list(win.property('selection')) == [idx]
    assert not qml_warnings.messages, qml_warnings.messages
