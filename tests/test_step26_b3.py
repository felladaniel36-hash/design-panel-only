"""Step 26 (B3): the Shape tool selects what you press; flipped shapes editable.

Owner spec:
- Hit-switch: a Shape-tool press hit-tests the cursor first; landing on a
  shape that is not the current selection switches ``selectedShape`` /
  ``selection`` to it before ``startShape`` continues (click-to-edit without
  Pick). An empty press keeps the marquee-against-selection behaviour; a
  press on the current selection edits it exactly as before.
- Flip: ``flipX``/``flipY`` are out of the early-return guard — the edit
  path is flip-aware through ``localShape`` (the press point maps into the
  UNFLIPPED local space; the renderer's flip transform mirrors it back), so
  handles land on the pressed corner, a corner drag moves the visually
  correct edge under the cursor and add-point inserts the node under the
  cursor. angle/skew/skewY stay guarded (out of scope, pinned here).

Run with ``QT_QPA_PLATFORM=offscreen pytest`` (set here too).
"""
import json
import math
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

pytest.importorskip('PySide6')

from PySide6.QtCore import (Q_ARG, QCoreApplication, QEvent, QMetaObject,  # noqa: E402
                            QPointF, QPoint, Q_RETURN_ARG, Qt)
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PANEL_QML = ROOT / 'design_editor' / 'Panel.qml'


def _panel():
    return PANEL_QML.read_text(encoding='utf-8')


# ---------------------------------------------------------------- source
def test_b3_hit_switch_and_flip_aware_edit_path_source_pins():
    """The press hit-tests first (switching selection onto the pressed
    shape), the flip flags are out of the early-return guard (angle/skew
    stay in it) and localShape / round-corner mirror per flip axis."""
    src = _panel()
    # hit-switch: topmost bbox hit is computed even with a valid selection
    assert 'B3 (Step 26): Shape press hit-tests the cursor first' in src
    assert 'if(hit>=0&&hit!==idx){' in src
    assert 'panel.selectedShape=hit;panel.selection=[hit];panel.selectedNodes=[]' in src
    # flip guard: angle/skew/skewY pinned, flip flags gone
    guard_start = src.index('const o=Tools.copy(shapes.get(idx))')
    guard_line = src[guard_start:src.index('\n', src.index('if(o.angle', guard_start))]
    assert 'o.angle||o.skew||o.skewY' in guard_line
    assert 'o.flipX' not in guard_line and 'o.flipY' not in guard_line
    # flip-aware mapping
    assert 'if(shapeBox.flipX)lx=1-lx' in src
    assert 'if(shapeBox.flipY)ly=1-ly' in src
    # round-corner drag delta mirrored per axis
    assert '(shapeBox.flipX?-dx:dx)*panel.gridSpec.w' in src
    assert '(shapeBox.flipY?-dy:dy)*panel.gridSpec.h' in src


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


def _pointer(window):
    return next(o for o in _walk(window.contentItem())
                if o.metaObject().indexOfProperty('activeBox') >= 0
                and o.metaObject().indexOfProperty('marqueeStart') >= 0)


def _nodes(window):
    ret = QMetaObject.invokeMethod(window, 'nodes', Q_RETURN_ARG('QVariant'))
    value = ret.toVariant() if hasattr(ret, 'toVariant') else ret
    return list(value or [])


def _send(window, etype, pos, button, buttons, modifiers=Qt.NoModifier):
    QCoreApplication.sendEvent(window, QMouseEvent(
        etype, QPointF(pos), QPointF(pos), button, buttons, modifiers))


def _spawn_rect(window, x, y, dx=70, dy=50):
    """R6 press-drag Rectangle spawn (returns nothing; node is last)."""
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


def _design_consts(window, idx=0):
    """(dox, doy, dwu, dhu): design origin + unit->window scale, calibrated
    from an unflipped shape (flip mirrors mapToScene, so calibrate early)."""
    n = _nodes(window)[idx]
    vsi = next(o for o in _walk(window.contentItem())
               if 'VectorShapeItem' in o.metaObject().className())
    ox, oy = vsi.mapToScene(QPointF(0, 0)).x(), vsi.mapToScene(QPointF(0, 0)).y()
    dwu, dhu = vsi.width() / n['sw'], vsi.height() / n['sh']
    return (ox - n['sx'] * dwu, oy - n['sy'] * dhu, dwu, dhu)


def _visual(n, dox, doy, dwu, dhu, node):
    """Window-space position of a vector node under the node's flip flags."""
    fx = node['x'] if not n.get('flipX') else 1 - node['x']
    fy = node['y'] if not n.get('flipY') else 1 - node['y']
    return (dox + (n['sx'] + fx * n['sw']) * dwu,
            doy + (n['sy'] + fy * n['sh']) * dhu)


# ---------------------------------------------------------------- behavioral
def test_b3_press_on_unselected_shape_switches_selection_and_edits(qapp):
    """Shape press lands on another shape -> selection switches to it and
    editing begins (segment mode), not a marquee against the old selection."""
    engine, backend, window = _boot()
    try:
        _spawn_rect(window, 250, 250)          # A
        _spawn_rect(window, 550, 400)          # B (selected by spawn)
        assert window.property('selectedShape') == 1
        dox, doy, dwu, dhu = _design_consts(window, 0)
        window.setProperty('tool', 'Shape')
        _pump(6)
        nA = _nodes(window)[0]
        ptr = _pointer(window)
        # press 3px inside A's top edge (inside the bbox, within grab range)
        px = dox + (nA['sx'] + nA['sw'] / 2) * dwu
        py = doy + nA['sy'] * dhu + 3
        _send(window, QEvent.Type.MouseButtonPress, QPointF(px, py),
              Qt.LeftButton, Qt.LeftButton)
        _pump(5)
        assert window.property('selectedShape') == 0, 'selection must switch to A'
        sel = window.property('selection')
        sel = sel.toVariant() if hasattr(sel, 'toVariant') else sel
        assert list(sel) == [0]
        assert ptr.property('shapeMode') == 'segment', \
            f'editing must begin, got {ptr.property("shapeMode")!r}'
        _send(window, QEvent.Type.MouseButtonRelease, QPointF(px, py),
              Qt.LeftButton, Qt.NoButton)
        _pump(4)
    finally:
        window.close()
        backend.shutdown()


def test_b3_empty_press_marquee_and_current_selection_press_unchanged(qapp):
    """Empty press with a valid selection keeps today's marquee-against-
    selection; pressing the current selection edits it (no switch)."""
    engine, backend, window = _boot()
    try:
        _spawn_rect(window, 250, 250)          # A (selected)
        dox, doy, dwu, dhu = _design_consts(window, 0)
        window.setProperty('tool', 'Shape')
        _pump(6)
        nA = _nodes(window)[0]
        ptr = _pointer(window)

        # empty press (inside the design, outside any shape)
        _send(window, QEvent.Type.MouseButtonPress, QPointF(150, 450),
              Qt.LeftButton, Qt.LeftButton)
        _pump(5)
        assert ptr.property('shapeMode') == 'marquee'
        assert window.property('selectedShape') == 0, 'selection kept'
        _send(window, QEvent.Type.MouseButtonRelease, QPointF(150, 450),
              Qt.LeftButton, Qt.NoButton)
        _pump(3)

        # press on the current selection's edge -> edits it
        px = dox + (nA['sx'] + nA['sw'] / 2) * dwu
        py = doy + nA['sy'] * dhu + 3
        _send(window, QEvent.Type.MouseButtonPress, QPointF(px, py),
              Qt.LeftButton, Qt.LeftButton)
        _pump(5)
        assert window.property('selectedShape') == 0
        assert ptr.property('shapeMode') == 'segment'
        _send(window, QEvent.Type.MouseButtonRelease, QPointF(px, py),
              Qt.LeftButton, Qt.NoButton)
        _pump(3)
    finally:
        window.close()
        backend.shutdown()


def test_b3_flipped_rect_handle_drag_and_add_point(qapp):
    """flipY'd rect: the radius handle renders at the pressed corner, an
    Alt node-drag moves that VISUAL corner under the cursor, and a proper
    double-click sequence adds the point under the cursor (not mirrored)."""
    engine, backend, window = _boot()
    try:
        _spawn_rect(window, 250, 250)          # A
        dox, doy, dwu, dhu = _design_consts(window, 0)
        window.setProperty('selectedShape', 0)
        window.setProperty('selection', [0])
        _pump(3)
        QMetaObject.invokeMethod(window, 'mirrorSelection',
                                 Q_ARG('QVariant', False))
        _pump(6)
        nA = _nodes(window)[0]
        assert nA['flipY'] is True
        window.setProperty('tool', 'Shape')
        _pump(5)
        ptr = _pointer(window)

        # press ~3px inside the VISUAL top-left corner of the box
        cx = dox + nA['sx'] * dwu + 3
        cy = doy + nA['sy'] * dhu + 3
        _send(window, QEvent.Type.MouseButtonPress, QPointF(cx, cy),
              Qt.LeftButton, Qt.LeftButton)
        _pump(5)
        assert ptr.property('shapeMode') in ('round-corner', 'node'), \
            f'corner press must edit, got {ptr.property("shapeMode")!r}'
        ra = ptr.property('radiusAnchor')
        ra = ra.toVariant() if hasattr(ra, 'toVariant') else ra
        if ra:
            ncur = _nodes(window)[0]
            hx, hy = _visual(ncur, dox, doy, dwu, dhu, ra)
            assert math.hypot(hx - cx, hy - cy) < 5.0, \
                f'radius handle at ({hx:.1f},{hy:.1f}), press at ({cx},{cy})'
        _send(window, QEvent.Type.MouseButtonRelease, QPointF(cx, cy),
              Qt.LeftButton, Qt.NoButton)
        _pump(4)

        # Alt bypasses round-corner -> node mode; drag the visual corner
        _send(window, QEvent.Type.MouseButtonPress, QPointF(cx, cy),
              Qt.LeftButton, Qt.LeftButton, Qt.AltModifier)
        _pump(5)
        assert ptr.property('shapeMode') == 'node'
        dx, dy = 14, 16
        _send(window, QEvent.Type.MouseMove, QPointF(cx + dx, cy + dy),
              Qt.NoButton, Qt.LeftButton, Qt.AltModifier)
        _pump(6)
        _send(window, QEvent.Type.MouseButtonRelease,
              QPointF(cx + dx, cy + dy), Qt.LeftButton, Qt.NoButton,
              Qt.AltModifier)
        _pump(6)
        n = _nodes(window)[0]
        assert n['flipY'] is True
        assert n['kind'] == 'Path', 'node drag converts to Path'
        vec = json.loads(n['vector'])
        # the moved corner's VISUAL position must sit at the cursor
        # (the press started 3px inside, so allow ~6px total)
        def _dist_cursor(p):
            vx, vy = _visual(n, dox, doy, dwu, dhu, p)
            return math.hypot(vx - (cx + dx), vy - (cy + dy))
        best = min(vec['nodes'], key=_dist_cursor)
        vx, vy = _visual(n, dox, doy, dwu, dhu, best)
        assert math.hypot(vx - (cx + dx), vy - (cy + dy)) < 6.0, \
            f'corner visual ({vx:.1f},{vy:.1f}) vs cursor ({cx + dx},{cy + dy})'

        # add-point: double-click sequence on the visual top edge
        window.setProperty('tool', 'Select')
        _pump(3)
        _spawn_rect(window, 300, 420, 80, 60)   # D -> index 1
        window.setProperty('selectedShape', 1)
        window.setProperty('selection', [1])
        _pump(3)
        QMetaObject.invokeMethod(window, 'mirrorSelection',
                                 Q_ARG('QVariant', False))
        _pump(6)
        assert _nodes(window)[1]['flipY'] is True
        window.setProperty('tool', 'Shape')
        _pump(4)
        nD = _nodes(window)[1]
        qx = dox + (nD['sx'] + nD['sw'] * 0.5) * dwu
        qy = doy + nD['sy'] * dhu + 3            # visual top edge, 3px in
        _send(window, QEvent.Type.MouseButtonPress, QPointF(qx, qy),
              Qt.LeftButton, Qt.LeftButton)
        _pump(4)
        _send(window, QEvent.Type.MouseButtonRelease, QPointF(qx, qy),
              Qt.LeftButton, Qt.NoButton)
        _pump(4)
        assert _pointer(window).property('shapeMode') == 'segment'
        QTest.mouseDClick(window, Qt.LeftButton, Qt.NoModifier,
                          QPoint(int(qx), int(qy)))
        _pump(6)
        _send(window, QEvent.Type.MouseButtonRelease, QPointF(qx, qy),
              Qt.LeftButton, Qt.NoButton)
        _pump(6)
        n = _nodes(window)[1]
        assert n['kind'] == 'Path', 'double-click on a segment adds a point'
        vec = json.loads(n['vector'])
        assert len(vec['nodes']) == 5, '4 corners + 1 inserted'
        best = min(vec['nodes'],
                   key=lambda p: math.hypot(
                       _visual(n, dox, doy, dwu, dhu, p)[0] - qx,
                       _visual(n, dox, doy, dwu, dhu, p)[1] - qy))
        vx, vy = _visual(n, dox, doy, dwu, dhu, best)
        assert math.hypot(vx - qx, vy - qy) < 6.0, \
            f'added node visual ({vx:.1f},{vy:.1f}) vs cursor ({qx},{qy})'
    finally:
        window.close()
        backend.shutdown()
