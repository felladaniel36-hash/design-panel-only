# -*- coding: utf-8 -*-
"""Step 42 (spec T5) — polygon side-count sub-menu replaces the SpinBox.

Gap Step-36 GAP #4, owner ruling = spec-literal form change: the editable
SpinBox (from:3 to:24) becomes a menu-trigger button (current value +
chevron) opening a Menu of every supported value 3–24, patterned on the
ellipseModes / Order menus. The write path is unchanged —
``panel.change(selectedShape, "sides", value)`` — and the render clamp
``Math.max(3, Math.min(24, …))`` stays as defense-in-depth.

Tests (stash-proofed — with Panel.qml reverted they fail at the menu /
geometry assertions):
  1. menu opens (objectName) with exactly entries 3…24 in order
  2. pick 8 -> sides==8 AND the rendered node geometry has 8 sides
     (item_geometry + computed outline + one notch-grip per side)
  3. AC range: pick 5 and 12 -> accurate regular-polygon vertices both ways
  4. extremes: pick 3 and 24 -> work; render-clamp source pin intact
  5. trigger button displays the current value (updates after a pick)
  6. regressions: default spawn sides still 5 (tools.js pin + spawn probe)

Regression scope: only tests/test_step20_guards.py pinned the control form
(``kind==="Polygon";from:3;to:24``) — its form assert was updated to the
menu (function renamed); its behavior assert
(``panel.change(panel.selectedShape,"sides"``) is untouched and green.
Step-25/26 midpoint+notch files have no form references (grepped) and run
untouched-green in the battery.
"""
import math
import os
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

pytest.importorskip('PySide6')

from PySide6.QtCore import (QEvent, QMetaObject, Q_RETURN_ARG,  # noqa: E402
                            QCoreApplication, QPointF, Qt)
from PySide6.QtGui import QMouseEvent  # noqa: E402

from design_editor.design_ir import item_geometry  # noqa: E402
from design_editor.vector_geometry import polygon_points  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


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


def _spawn_polygon(window):
    """R6 spawn through the real generic-creator flow (step-25 recipe);
    returns the new node's index."""
    n0 = len(_nodes(window))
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
    ns = _nodes(window)
    assert len(ns) == n0 + 1, f'polygon spawn failed ({n0}->{len(ns)})'
    idx = len(ns) - 1
    assert ns[idx]['kind'] == 'Polygon'
    assert window.property('selectedShape') == idx
    return idx


def _node(window, idx):
    return _nodes(window)[idx]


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


def _find_obj(window, name):
    """QObject-level find (menus live outside the visual tree)."""
    for obj in window.findChildren(object):
        try:
            if obj.property('objectName') == name:
                return obj
        except RuntimeError:
            continue
    return None


def _open_menu(window):
    """Click the trigger button and return the visible menu."""
    btn = _find_by_name(window, 'polygonSidesButton')
    assert btn is not None, 'polygon sides trigger button missing'
    assert btn.isVisible(), 'trigger button must be visible for a Polygon'
    _click_item(window, btn)
    menu = _find_obj(window, 'polygonSidesMenu')
    assert menu is not None, 'polygonSidesMenu missing'
    assert menu.property('visible') is True, 'menu must open on click'
    return menu


def _menu_entries(menu):
    return [o for o in menu.findChildren(object)
            if o.metaObject().className().startswith('MenuItem')]


def _pick(window, label):
    """Open the menu and trigger the entry whose text == label.

    QTest mouse events (not raw sendEvent): a trigger-close of the menu
    leaves grab state that swallows the next raw synthetic press — QTest's
    full sequence survives reopen cycles (verified empirically)."""
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    menu = _open_menu(window)
    item = next((i for i in _menu_entries(menu)
                 if str(i.property('text')) == str(label)), None)
    assert item is not None, f'entry {label} missing from the menu'
    c = item.mapToItem(window.contentItem(), item.width() / 2,
                       item.height() / 2)
    pt = QPoint(int(c.x()), int(c.y()))
    QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, pt)
    _pump(3)
    QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, pt)
    _pump(6)
    assert menu.property('visible') is False, \
        'menu must close after triggering an entry'
    return menu


def _geom_sides(node):
    g = item_geometry(node)
    assert g.get('type') == 'polygon', f'unexpected geometry {g}'
    return int(g['sides'])


def _outline(node):
    """Computed percent-space outline the renderer/export consume."""
    return polygon_points(int(node['sides']), node.get('notches') or '')


def _expected_outline(n):
    return [(50 + 50 * math.sin(i * math.tau / n),
             50 - 50 * math.cos(i * math.tau / n)) for i in range(n)]


def _assert_outline(node, n):
    got = _outline(node)
    assert len(got) == n, f'outline must have {n} vertices, got {len(got)}'
    want = _expected_outline(n)
    for i, (g, w) in enumerate(zip(got, want)):
        assert g[0] == pytest.approx(w[0], abs=1e-9), f'vertex {i} x'
        assert g[1] == pytest.approx(w[1], abs=1e-9), f'vertex {i} y'


def _grips(window):
    out = []
    for obj in _walk(window.contentItem()):
        try:
            if (obj.metaObject().indexOfProperty('objectName') >= 0
                    and obj.property('objectName') == 'notch-grip'):
                out.append(obj)
        except RuntimeError:
            continue
    return out


# ------------------------------------------------------------------ tests
def test_menu_opens_with_entries_3_to_24(win, qml_warnings):
    """T42-1: the trigger opens the named menu with exactly the supported
    values 3..24 as individual entries, in ascending order."""
    _spawn_polygon(win)
    menu = _open_menu(win)
    items = _menu_entries(menu)
    texts = [str(i.property('text')) for i in items]
    assert len(items) == 22, f'expected 22 entries, got {len(items)}'
    assert texts == [str(v) for v in range(3, 25)], texts
    # label spot-checks (spec)
    assert texts[0] == '3' and texts[2] == '5'
    assert texts[5] == '8' and texts[9] == '12' and texts[-1] == '24'
    assert not qml_warnings.messages, qml_warnings.messages


def test_pick_8_updates_sides_and_rendered_geometry(win, qml_warnings):
    """T42-2: picking 8 writes sides=8 through the recorded path and the
    RENDERED node has 8 sides — geometry descriptor, computed outline, and
    one rendered notch-grip per side."""
    idx = _spawn_polygon(win)
    _pick(win, '8')
    node = _node(win, idx)
    assert int(node['sides']) == 8, 'field must be 8 after the pick'
    assert _geom_sides(node) == 8, 'render/export geometry descriptor'
    _assert_outline(node, 8)
    # live re-render probe: one grip per side on the canvas (step-25 contract)
    win.setProperty('tool', 'Shape')
    _pump(6)
    assert len(_grips(win)) == 8, \
        f'rendered grips must equal the side count, got {len(_grips(win))}'
    assert not qml_warnings.messages, qml_warnings.messages


def test_ac_range_pick_5_and_12_accurate_geometry(win, qml_warnings):
    """T42-3: the AC range values 5 and 12 both produce accurate regular
    n-gon vertices (exact pre-notch formula, both directions)."""
    idx = _spawn_polygon(win)

    _pick(win, '5')
    node = _node(win, idx)
    assert int(node['sides']) == 5
    assert _geom_sides(node) == 5
    _assert_outline(node, 5)

    _pick(win, '12')
    node = _node(win, idx)
    assert int(node['sides']) == 12
    assert _geom_sides(node) == 12
    _assert_outline(node, 12)
    assert not qml_warnings.messages, qml_warnings.messages


def test_extremes_3_and_24_and_render_clamp_pin(win, qml_warnings):
    """T42-4: the extremes work; the render clamp stays as defense-in-depth
    (source pin)."""
    idx = _spawn_polygon(win)

    _pick(win, '3')
    node = _node(win, idx)
    assert int(node['sides']) == 3
    assert _geom_sides(node) == 3
    _assert_outline(node, 3)

    _pick(win, '24')
    node = _node(win, idx)
    assert int(node['sides']) == 24
    assert _geom_sides(node) == 24
    _assert_outline(node, 24)

    panel = (REPO / 'design_editor' / 'Panel.qml').read_text(encoding='utf-8')
    assert 'const count=Math.max(3,Math.min(24,Number(o.sides)||5))' in panel, \
        'render clamp must stay in place'
    assert not qml_warnings.messages, qml_warnings.messages


def test_trigger_button_displays_current_value(win, qml_warnings):
    """T42-5: the button shows the live side count and updates after a
    pick."""
    _spawn_polygon(win)
    btn = _find_by_name(win, 'polygonSidesButton')
    assert btn is not None
    assert btn.property('text') == 'Sides: 5', btn.property('text')
    _pick(win, '8')
    btn = _find_by_name(win, 'polygonSidesButton')
    assert btn.property('text') == 'Sides: 8', btn.property('text')
    assert not qml_warnings.messages, qml_warnings.messages


def test_default_spawn_sides_unchanged(win, qml_warnings):
    """T42-6: polygon spawn defaults are untouched — tools.js still ships
    sides:5 and a fresh spawn probes at 5."""
    tools = (REPO / 'design_editor' / 'tools.js').read_text(encoding='utf-8')
    assert 'sides:5' in tools, 'tools.js default must stay sides:5'
    idx = _spawn_polygon(win)
    node = _node(win, idx)
    assert int(node['sides']) == 5, 'fresh spawn must default to 5 sides'
    assert _geom_sides(node) == 5
    _assert_outline(node, 5)
    assert not qml_warnings.messages, qml_warnings.messages
