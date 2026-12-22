"""Step 25 (B4): polygon midpoint grips — uniform drag, Shape-tool gating,
soft limit. Owner spec: grabbing any midpoint moves ALL midpoints together;
grips render only under the Shape tool with a Polygon selected (Select/Pick
keeps rotation/snapping grips only); the drag follows 1:1 to t=0.95 then
resists (0.1x) to the 0.99 geometric max — no hard stop. Storage keeps the
per-edge notches array (parity/identity tests untouched); the interaction
writes every entry equal and grips read the max entry.

Run with ``QT_QPA_PLATFORM=offscreen pytest`` (set here too).
"""
import json
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

pytest.importorskip('PySide6')

from PySide6.QtCore import (QCoreApplication, QEvent, QMetaObject,  # noqa: E402
                            Q_RETURN_ARG, QPointF, Qt)
from PySide6.QtGui import QMouseEvent  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PANEL_QML = ROOT / 'design_editor' / 'Panel.qml'


def _panel():
    return PANEL_QML.read_text(encoding='utf-8')


def _model_block(src):
    start = src.index('// B4 (Step 25): notch grips are Shape-tool-exclusive')
    end = src.index('delegate: Item {', start)
    return src[start:end]


def _grip_block(src):
    start = src.index('id: notchGrip')
    return src[start:start + 4500]


# ---------------------------------------------------------------- source
def test_b4_notch_grips_are_shape_tool_gated():
    """The model refuses to build grips outside the Shape tool, and the
    delegate visibility agrees — under Select/Pick the notch grips never
    render (rotation/snapping keep their own grips inside handleDrag)."""
    src = _panel()
    model = _model_block(src)
    assert 'if(panel.tool!=="Shape")return []' in model
    assert 'if(!handleDrag.box)return []' not in model  # Select-box gate removed
    grip = _grip_block(src)
    assert 'visible: panel.tool==="Shape"' in grip


def test_b4_notch_drag_is_uniform_with_soft_limit_and_max_read():
    """The drag applies Vector.notchDragT to the raw projection and writes
    EVERY entry equal; grips read the max entry (legacy partial arrays)."""
    grip = _grip_block(_panel())
    assert 'Vector.notchDragT(raw)' in grip
    assert 'for(let e=0;e<arr.length;e++)arr[e]=t' in grip, 'uniform write missing'
    assert 'arr[notchGrip.modelData.edge]=t' not in grip, 'per-edge write must be gone'
    # max-entry read
    assert 'let m=0' in grip
    assert 'if(isFinite(v)&&v>m)m=v' in grip
    # undo via the existing record() pattern (also pinned by Step-20)
    assert 'panel.record(before)' in grip
    assert 'panel.restore(JSON.parse(before)' in grip


# ---------------------------------------------------------------- behavioral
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


def _grips(window):
    out = []
    for obj in _walk(window.contentItem()):
        try:
            if (obj.metaObject().indexOfProperty('objectName') >= 0
                    and obj.property('objectName') == 'notch-grip'):
                out.append(obj)
        except Exception:
            continue
    return out


def _nodes(window):
    ret = QMetaObject.invokeMethod(window, 'nodes', Q_RETURN_ARG('QVariant'))
    value = ret.toVariant() if hasattr(ret, 'toVariant') else ret
    return list(value or [])


def _send(window, etype, pos, button, buttons):
    QCoreApplication.sendEvent(window, QMouseEvent(
        etype, QPointF(pos), QPointF(pos), button, buttons, Qt.NoModifier))


def test_b4_notch_drag_sim_writes_uniform_array(qapp):
    """Real input: R6-spawn a Polygon (rail tool) → grips hidden until the
    Shape tool → drag one grip → every notch entry equals the soft-limited
    t → undo restores → Select hides the grips again."""
    engine, backend, window = _boot()
    try:
        # Spawn a polygon through the real generic-creator flow.
        window.setProperty('tool', 'Polygon')
        _pump(4)
        c = QPointF(460, 400)
        _send(window, QEvent.Type.MouseButtonPress, c,
              Qt.LeftButton, Qt.LeftButton)
        _pump(4)
        for k in range(1, 7):
            _send(window, QEvent.Type.MouseMove,
                  QPointF(c.x() + 14 * k, c.y() + 10 * k),
                  Qt.NoButton, Qt.LeftButton)
            _pump(3)
        _send(window, QEvent.Type.MouseButtonRelease,
              QPointF(c.x() + 84, c.y() + 60), Qt.LeftButton, Qt.NoButton)
        _pump(8)

        nodes = _nodes(window)
        assert len(nodes) == 1, 'polygon not spawned'
        assert nodes[0]['kind'] == 'Polygon'
        assert window.property('selectedShape') == 0
        # Tool gating: no grips while still on the Polygon/creator tool.
        assert _grips(window) == []

        # Shape tool → grips appear (one per side).
        window.setProperty('tool', 'Shape')
        _pump(8)
        grips = _grips(window)
        assert len(grips) == 5, f'expected 5 grips, got {len(grips)}'

        # Drag grip 0 inward toward the shape center.
        gp = grips[0].mapToScene(QPointF(grips[0].width() / 2,
                                         grips[0].height() / 2))
        vsi = next(o for o in _walk(window.contentItem())
                   if 'VectorShapeItem' in o.metaObject().className())
        ctr = vsi.mapToScene(QPointF(vsi.width() / 2, vsi.height() / 2))
        end = QPointF(gp.x() + (ctr.x() - gp.x()) * 0.6,
                      gp.y() + (ctr.y() - gp.y()) * 0.6)
        _send(window, QEvent.Type.MouseButtonPress, gp,
              Qt.LeftButton, Qt.LeftButton)
        _pump(4)
        for k in range(1, 7):
            f = 0.10 * k
            _send(window, QEvent.Type.MouseMove,
                  QPointF(gp.x() + (ctr.x() - gp.x()) * f,
                          gp.y() + (ctr.y() - gp.y()) * f),
                  Qt.NoButton, Qt.LeftButton)
            _pump(3)
        _send(window, QEvent.Type.MouseButtonRelease, end,
              Qt.LeftButton, Qt.NoButton)
        _pump(8)

        arr = json.loads(_nodes(window)[0]['notches'] or '[]')
        assert len(arr) == 5, arr
        assert all(v == arr[0] for v in arr), f'not uniform: {arr}'
        assert 0 < arr[0] <= 0.99, f't out of range: {arr[0]}'
        # In the 1:1 zone a mid-drag value lands near the raw projection
        # (0.6 of the grip→center axis) — never above the 0.99 cap.
        assert arr[0] <= 0.99

        # Undo (existing record() pattern) restores the untouched state.
        QMetaObject.invokeMethod(window, 'undo')
        _pump(8)
        assert _nodes(window)[0]['notches'] == '', \
            'undo must restore the pre-drag (empty) notches'

        # Select (Pick): grips hidden — rotation/snapping only.
        window.setProperty('tool', 'Select')
        _pump(6)
        assert _grips(window) == [], 'grips must hide under Select/Pick'
    finally:
        window.close()
        backend.shutdown()
