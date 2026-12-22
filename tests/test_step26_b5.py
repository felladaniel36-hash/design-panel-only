"""Step 26 (B5): the Pen draws strict straight polylines.

Owner spec:
- Pen points store zero handles ``[x, y, 0, 0]`` regardless of
  press→release jitter — that jitter delta fed ``vector.js read()``'s
  symmetrical-handle branch, which emitted ``C`` curves for what must be a
  polyline. Position (including the Shift-snapped px/py) is unchanged.
- Pen-built nodes force ``curve:0``; the Shape-tool ``curve:50`` default
  stays in tools.js (only this pen entry point opts out).

Run with ``QT_QPA_PLATFORM=offscreen pytest`` (set here too).
"""
import json
import os
import subprocess

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

pytest.importorskip('PySide6')

from PySide6.QtCore import (Q_ARG, QCoreApplication, QEvent, QMetaObject,  # noqa: E402
                            QPointF, Q_RETURN_ARG, Qt)
from PySide6.QtGui import QMouseEvent  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PANEL_QML = ROOT / 'design_editor' / 'Panel.qml'
TOOLS_JS = ROOT / 'design_editor' / 'tools.js'

_JS_COMMANDS = '''
const { loadQmlLib } = require('./tests/js/qmlib');
const V = loadQmlLib('vector.js');
const node = JSON.parse(process.argv[1]);
console.log(V.commands(V.read(node)));
'''


def _panel():
    return PANEL_QML.read_text(encoding='utf-8')


# ---------------------------------------------------------------- source
def test_b5_pen_stores_zero_handles_and_forces_curve_zero():
    """The release concat stores [px, py, 0, 0] (snap kept, jitter dropped)
    and addPath — the pen entry point — forces curve:0 while the Shape-tool
    curve:50 default remains in tools.js."""
    src = _panel()
    assert 'panel.penPoints=panel.penPoints.concat([[px,py,0,0]])' in src
    assert 'ex-startX,ey-startY]])' not in src, 'jitter handles must be gone'
    addpath = src[src.index('function addPath('):src.index('function finishPen(')]
    assert 'curve:0' in addpath
    tools = TOOLS_JS.read_text(encoding='utf-8')
    assert 'curve:50' in tools, 'Shape-tool curve default must stay'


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


def _nodes(window):
    ret = QMetaObject.invokeMethod(window, 'nodes', Q_RETURN_ARG('QVariant'))
    value = ret.toVariant() if hasattr(ret, 'toVariant') else ret
    return list(value or [])


def _send(window, etype, pos, button, buttons, modifiers=Qt.NoModifier):
    QCoreApplication.sendEvent(window, QMouseEvent(
        etype, QPointF(pos), QPointF(pos), button, buttons, modifiers))


def _pen_click(window, press, release, modifiers=Qt.NoModifier):
    _send(window, QEvent.Type.MouseButtonPress, QPointF(*press),
          Qt.LeftButton, Qt.LeftButton, modifiers)
    _pump(3)
    if press != release:
        _send(window, QEvent.Type.MouseMove, QPointF(*release),
              Qt.NoButton, Qt.LeftButton, modifiers)
        _pump(2)
    _send(window, QEvent.Type.MouseButtonRelease, QPointF(*release),
          Qt.LeftButton, Qt.NoButton, modifiers)
    _pump(3)


def _finish(window, closed=False):
    QMetaObject.invokeMethod(window, 'finishPen', Q_ARG('QVariant', closed))
    _pump(6)


def _points(node):
    pts = node.get('points')
    if isinstance(pts, str):
        pts = json.loads(pts)
    return pts or []


def _commands(node):
    payload = json.dumps({'kind': 'Path', 'closed': bool(node.get('closed')),
                          'points': _points(node),
                          'vector': node.get('vector', '')})
    proc = subprocess.run(['node', '-e', _JS_COMMANDS, payload],
                          cwd=str(ROOT), capture_output=True, text=True,
                          timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stdout.strip()


# ---------------------------------------------------------------- behavioral
def test_b5_jittered_clicks_still_produce_a_straight_polyline(qapp):
    """press != release on every click (the old jitter source): the stored
    points carry [0, 0] handles, the vector nodes are corner-only, curve is
    0 and the rendered commands contain no C curves."""
    engine, backend, window = _boot()
    try:
        window.setProperty('tool', 'Pen')
        _pump(5)
        for press, release in (((300, 300), (307, 305)),
                               ((430, 350), (423, 356)),
                               ((540, 300), (546, 294))):
            _pen_click(window, press, release)
        _finish(window, closed=False)
        node = _nodes(window)[-1]
        assert node['kind'] == 'Path'
        assert node.get('curve') in (0, 0.0), f"curve={node.get('curve')!r}"
        pts = _points(node)
        assert len(pts) == 3, pts
        for p in pts:
            assert len(p) >= 4 and p[2] == 0 and p[3] == 0, \
                f'jitter must not leak into handles: {p}'
        vec = json.loads(node['vector'])
        for nd in vec['nodes']:
            assert nd.get('incoming') is None and nd.get('outgoing') is None
            assert nd.get('type') == 'corner'
        cmds = _commands(node)
        assert 'C' not in cmds, f'polyline must not render curves: {cmds}'
        assert cmds.count('L') == 2, cmds
    finally:
        window.close()
        backend.shutdown()


def test_b5_exact_click_path_unchanged_and_close_still_works(qapp):
    """Exact clicks (press == release) keep the straight 3-point polyline;
    finishPen(true) still closes the path."""
    engine, backend, window = _boot()
    try:
        window.setProperty('tool', 'Pen')
        _pump(5)
        for pt in ((300, 300), (430, 350), (540, 300)):
            _pen_click(window, pt, pt)
        _finish(window, closed=False)
        node = _nodes(window)[-1]
        pts = _points(node)
        assert len(pts) == 3
        for p in pts:
            assert p[2] == 0 and p[3] == 0
        vec = json.loads(node['vector'])
        assert vec['closed'] is False
        assert all(nd['type'] == 'corner' for nd in vec['nodes'])
        assert 'C' not in _commands(node)

        # closing path unchanged
        window.setProperty('tool', 'Pen')
        _pump(4)
        for pt in ((300, 450), (400, 450), (400, 520)):
            _pen_click(window, pt, pt)
        _finish(window, closed=True)
        node = _nodes(window)[-1]
        vec = json.loads(node['vector'])
        assert vec['closed'] is True
        assert 'Z' in _commands(node)
        for p in _points(node):
            assert p[2] == 0 and p[3] == 0
    finally:
        window.close()
        backend.shutdown()


def test_b5_shift_snap_moves_position_only(qapp):
    """Shift placement snaps the point onto a 45-degree multiple of the
    screen-space segment (position only) and still stores zero handles."""
    engine, backend, window = _boot()
    try:
        window.setProperty('tool', 'Pen')
        _pump(5)
        _pen_click(window, (300, 300), (300, 300))
        # off-grid candidate: 100px right, 30px down — Shift snaps the angle
        _pen_click(window, (400, 330), (400, 330), Qt.ShiftModifier)
        _finish(window, closed=False)
        node = _nodes(window)[-1]
        pts = _points(node)
        assert len(pts) == 2, pts
        for p in pts:
            assert p[2] == 0 and p[3] == 0, 'snap must not add handles'
        # screen-space segment lies on a 45-degree multiple
        n = node

        def _walk(item):
            for child in item.childItems():
                yield child
                yield from _walk(child)
        vsi = next(o for o in _walk(window.contentItem())
                   if 'VectorShapeItem' in o.metaObject().className())
        dwu, dhu = vsi.width() / n['sw'], vsi.height() / n['sh']
        a, b = pts[0], pts[1]
        ddx = (b[0] - a[0]) * n['sw'] * dwu
        ddy = (b[1] - a[1]) * n['sh'] * dhu
        # snapped: horizontal, vertical or exactly diagonal (45° multiple)
        on_grid = (abs(ddx) < 1.5 or abs(ddy) < 1.5
                   or abs(abs(ddx) - abs(ddy)) < 1.5)
        assert on_grid, f'segment ({ddx:.1f}, {ddy:.1f}) not on a 45° multiple'
        # the raw direction (100, 30) is NOT on the grid -> the snap moved it
        raw = (100.0, 30.0)
        assert not (abs(abs(raw[0]) - abs(raw[1])) < 1.5
                    or raw[1] < 1.5), 'raw direction already on grid (bad probe)'
        vec = json.loads(node['vector'])
        assert all(nd['type'] == 'corner' for nd in vec['nodes'])
    finally:
        window.close()
        backend.shutdown()
