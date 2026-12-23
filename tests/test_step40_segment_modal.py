# -*- coding: utf-8 -*-
"""Step 40 (spec T2) — Shape right-click segment modal.

Right-click a segment with the Shape tool on the selected object → context
menu at the cursor with exactly two actions:

  Convert to Straight Line — drops the curve on that segment (a.out / b.in
  nulled), straight connection;
  Make Curve — curves a straight segment and reveals the two standard
  Bézier control handles (changeSegments produces a.out / b.in).

Both mutate only that segment (node count unchanged, other segments
byte-identical), record exactly one undo entry, and close the menu. The
hit-test is the double-click flow's own (ShapeTool.begin -> hit()); the
action reuses changeSegments() by staging the pair as selectedNodes — the
same node-selection state the Segment-button path uses.

Tests (stash-proofed — with Panel.qml reverted they fail at the menu/convert
assertions):
  1. right-click mid-segment → modal visible, exactly the two actions
  2. Make Curve → handles on that segment only, node count unchanged,
     other segments byte-identical, menu closes, pair becomes selected
  3. Convert to Straight Line → that segment's handles gone, the other
     segment's handles (and every other node) untouched
  4. right-click on a node → no modal, no state change
  5. right-click empty canvas → nothing (no modal, no selection/state change)
  6. Segment-button → segmentMenu regression (existing flow still converts)
  7. one undo restores the pre-conversion state

Run with ``QT_QPA_PLATFORM=offscreen pytest`` (set here too).
"""
import json
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

pytest.importorskip('PySide6')

from PySide6.QtCore import (Q_ARG, QEvent, QMetaObject, QPointF,  # noqa: E402
                            Qt)

from tests.test_step26_b3 import (  # noqa: E402
    _boot, _design_consts, _nodes, _pump, _send, _spawn_rect, _walk)

STRAIGHT_VECTOR = {
    'closed': True,
    'nodes': [
        {'x': 0, 'y': 0, 'incoming': None, 'outgoing': None, 'type': 'corner'},
        {'x': 1, 'y': 0, 'incoming': None, 'outgoing': None, 'type': 'corner'},
        {'x': 1, 'y': 1, 'incoming': None, 'outgoing': None, 'type': 'corner'},
        {'x': 0, 'y': 1, 'incoming': None, 'outgoing': None, 'type': 'corner'},
    ],
}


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


def _change(window, idx, key, value):
    QMetaObject.invokeMethod(window, 'change',
                             Q_ARG('QVariant', idx),
                             Q_ARG('QVariant', key),
                             Q_ARG('QVariant', value))
    _pump(4)


def _make_path(window, x=300, y=300, w=80, h=60):
    """Spawn a rect and turn it into a selected straight 4-node Path."""
    _spawn_rect(window, x, y, w, h)
    idx = len(_nodes(window)) - 1
    _change(window, idx, 'vector', json.dumps(STRAIGHT_VECTOR))
    _change(window, idx, 'closed', True)
    _change(window, idx, 'kind', 'Path')
    window.setProperty('selectedShape', idx)
    window.setProperty('selection', [idx])
    window.setProperty('selectedNodes', [])
    window.setProperty('tool', 'Shape')
    _pump(5)
    assert _nodes(window)[idx]['kind'] == 'Path'
    return idx


def _top_mid_point(window, idx):
    """Window point 3px inside the top edge's midpoint (segment, not node)."""
    dox, doy, dwu, dhu = _design_consts(window, idx)
    n = _nodes(window)[idx]
    qx = dox + (n['sx'] + 0.5 * n['sw']) * dwu
    qy = doy + n['sy'] * dhu + 3
    return qx, qy


def _right_click(window, x, y):
    _send(window, QEvent.Type.MouseButtonPress, QPointF(x, y),
          Qt.RightButton, Qt.RightButton)
    _pump(3)
    _send(window, QEvent.Type.MouseButtonRelease, QPointF(x, y),
          Qt.RightButton, Qt.NoButton)
    _pump(6)


def _find_obj(window, name):
    for obj in window.findChildren(object):
        try:
            if obj.property('objectName') == name:
                return obj
        except RuntimeError:
            continue
    return None


def _menu_items(menu):
    # declared MenuItems are MenuItem_QMLTYPE_NN — the substring filter must
    # exclude the item's own contentItem helpers (QQuickMenuItemIconLabel,
    # QQuickMnemonicLabel) which also contain "MenuItem"/live under the item.
    return [o for o in menu.findChildren(object)
            if o.metaObject().className().startswith('MenuItem')
            or o.metaObject().className() == 'QQuickMenuItem']


def _click_item(window, item):
    c = item.mapToItem(window.contentItem(),
                       item.width() / 2, item.height() / 2)
    pt = (c.x(), c.y())
    _send(window, QEvent.Type.MouseButtonPress, QPointF(*pt),
          Qt.LeftButton, Qt.LeftButton)
    _pump(2)
    _send(window, QEvent.Type.MouseButtonRelease, QPointF(*pt),
          Qt.LeftButton, Qt.NoButton)
    _pump(6)


def _action_item(window, name):
    item = _find_obj(window, name)
    assert item is not None, f'menu action {name} missing'
    return item


def _vector(window, idx):
    return json.loads(_nodes(window)[idx]['vector'])


def _selected_nodes(window):
    v = window.property('selectedNodes')
    v = v.toVariant() if hasattr(v, 'toVariant') else v
    return list(v or [])


# ------------------------------------------------------------------ 1 modal
def test_right_click_mid_segment_opens_two_action_modal(qapp, qml_warnings):
    engine, backend, window = _boot()
    try:
        idx = _make_path(window)
        qx, qy = _top_mid_point(window, idx)
        _right_click(window, qx, qy)

        menu = _find_obj(window, 'shapeSegmentMenu')
        assert menu is not None, 'segment modal missing'
        assert menu.property('visible') is True, \
            'menu must be visible after a segment right-click'
        items = _menu_items(menu)
        assert len(items) == 2, f'exactly two actions, got {len(items)}'
        assert [i.property('text') for i in items] == \
            ['Convert to Straight Line', 'Make Curve']
        assert {i.property('objectName') for i in items} == \
            {'segmentMenuToLine', 'segmentMenuMakeCurve'}
        assert not qml_warnings.messages, qml_warnings.messages
    finally:
        window.close()
        backend.shutdown()


# ------------------------------------------------------------- 2 make curve
def test_make_curve_converts_only_that_segment(qapp, qml_warnings):
    engine, backend, window = _boot()
    try:
        idx = _make_path(window)
        before = _vector(window, idx)
        qx, qy = _top_mid_point(window, idx)
        _right_click(window, qx, qy)
        menu = _find_obj(window, 'shapeSegmentMenu')
        assert menu.property('visible') is True
        _click_item(window, _action_item(window, 'segmentMenuMakeCurve'))
        _pump(6)

        assert menu.property('visible') is False, 'menu closes after action'
        after = _vector(window, idx)
        assert len(after['nodes']) == len(before['nodes']) == 4, \
            'node count unchanged'
        # the top segment (pair 0,1) gained both standard handles
        assert after['nodes'][0]['outgoing'] is not None, 'a.out missing'
        assert after['nodes'][1]['incoming'] is not None, 'b.in missing'
        # the same nodes' OTHER handles stay straight
        assert after['nodes'][0]['incoming'] is None
        assert after['nodes'][1]['outgoing'] is None
        # every other node is byte-identical
        for i in (2, 3):
            assert after['nodes'][i] == before['nodes'][i], \
                f'node {i} must be untouched'
        # both endpoints become the selected pair (handles reveal at once)
        assert _selected_nodes(window) == [0, 1], _selected_nodes(window)
        assert not qml_warnings.messages, qml_warnings.messages
    finally:
        window.close()
        backend.shutdown()


# ------------------------------------------------- 3 convert to straight line
def test_convert_to_straight_line_drops_only_that_segment(qapp, qml_warnings):
    engine, backend, window = _boot()
    try:
        idx = _make_path(window)
        # hand-author handles on TWO segments: top (0,1) and right (1,2)
        vec = json.loads(json.dumps(STRAIGHT_VECTOR))
        vec['nodes'][0]['outgoing'] = {'x': 0.33, 'y': 0}
        vec['nodes'][1]['incoming'] = {'x': 0.66, 'y': 0}
        vec['nodes'][1]['outgoing'] = {'x': 1, 'y': 0.33}
        vec['nodes'][2]['incoming'] = {'x': 1, 'y': 0.66}
        _change(window, idx, 'vector', json.dumps(vec))
        before = _vector(window, idx)

        qx, qy = _top_mid_point(window, idx)
        _right_click(window, qx, qy)
        menu = _find_obj(window, 'shapeSegmentMenu')
        assert menu.property('visible') is True
        _click_item(window, _action_item(window, 'segmentMenuToLine'))
        _pump(6)

        assert menu.property('visible') is False, 'menu closes after action'
        after = _vector(window, idx)
        assert len(after['nodes']) == len(before['nodes']) == 4, \
            'node count unchanged'
        # top segment straight: its two handles gone
        assert after['nodes'][0]['outgoing'] is None, 'a.out must be dropped'
        assert after['nodes'][1]['incoming'] is None, 'b.in must be dropped'
        # the right segment keeps ITS handles (only the pair is touched)
        assert after['nodes'][1]['outgoing'] == {'x': 1, 'y': 0.33}
        # every node outside the pair is fully byte-identical
        for i in (2, 3):
            assert after['nodes'][i] == before['nodes'][i], \
                f'node {i} must be untouched'
        # pair anchors unchanged too
        for i in (0, 1):
            assert after['nodes'][i]['x'] == before['nodes'][i]['x']
            assert after['nodes'][i]['y'] == before['nodes'][i]['y']
        assert after['nodes'][0]['incoming'] == before['nodes'][0]['incoming']
        assert not qml_warnings.messages, qml_warnings.messages
    finally:
        window.close()
        backend.shutdown()


# --------------------------------------------------------------- 4 node hit
def test_right_click_on_node_opens_no_modal(qapp, qml_warnings):
    engine, backend, window = _boot()
    try:
        idx = _make_path(window)
        dox, doy, dwu, dhu = _design_consts(window, idx)
        n = _nodes(window)[idx]
        # the top-left corner node itself
        qx = dox + n['sx'] * dwu
        qy = doy + n['sy'] * dhu
        sel_before = _selected_nodes(window)
        shape_before = window.property('selectedShape')
        _right_click(window, qx, qy)

        menu = _find_obj(window, 'shapeSegmentMenu')
        assert menu is None or menu.property('visible') is False, \
            'a node right-click must not open the segment modal'
        assert window.property('shapeSegTarget') is None, \
            'no pending segment target after a node right-click'
        assert _selected_nodes(window) == sel_before
        assert window.property('selectedShape') == shape_before
        assert not qml_warnings.messages, qml_warnings.messages
    finally:
        window.close()
        backend.shutdown()


# ------------------------------------------------------------- 5 empty hit
def test_right_click_empty_canvas_changes_nothing(qapp, qml_warnings):
    engine, backend, window = _boot()
    try:
        _make_path(window)
        before_nodes = _nodes(window)
        shape_before = window.property('selectedShape')
        sel_before = list(window.property('selection'))
        nodesel_before = _selected_nodes(window)
        tool_before = window.property('tool')
        # inside the design, far outside the path box (300,300)+(80,60)
        _right_click(window, 150, 470)

        menu = _find_obj(window, 'shapeSegmentMenu')
        assert menu is None or menu.property('visible') is False, \
            'an empty-canvas right-click must not open the modal'
        assert window.property('shapeSegTarget') is None
        assert _nodes(window) == before_nodes, 'no content change'
        assert window.property('selectedShape') == shape_before
        assert list(window.property('selection')) == sel_before
        assert _selected_nodes(window) == nodesel_before
        assert window.property('tool') == tool_before
        assert not qml_warnings.messages, qml_warnings.messages
    finally:
        window.close()
        backend.shutdown()


# ------------------------------------------------- 6 Segment-button regression
def test_segment_button_path_still_converts(qapp, qml_warnings):
    engine, backend, window = _boot()
    try:
        idx = _make_path(window)
        before = _vector(window, idx)
        # the Segment button appears when >=2 nodes are chosen
        window.setProperty('selectedNodes', [0, 1])
        # The strip's RowLayout only polishes once the window is shown —
        # without it every strip button stacks at the origin and the later
        # ComboBox sibling covers Segment, swallowing the click.
        window.show()
        _pump(8)
        button = next(
            (o for o in _walk(window.contentItem())
             if o.property('text') == 'Segment'
             and 'StudioButton' in o.metaObject().className()), None)
        assert button is not None and button.isVisible(), \
            'Segment button must be visible with two chosen nodes'
        from PySide6.QtCore import QPoint
        from PySide6.QtTest import QTest
        c = button.mapToItem(window.contentItem(), button.width() / 2,
                             button.height() / 2)
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier,
                         QPoint(int(c.x()), int(c.y())))
        _pump(6)
        to_curve = next(
            (o for o in window.findChildren(object)
             if o.property('text') == 'To curve'), None)
        assert to_curve is not None, 'segmentMenu item missing'
        assert to_curve.property('visible'), \
            'segmentMenu must be open after the Segment click'
        _click_item(window, to_curve)
        _pump(6)

        after = _vector(window, idx)
        assert after['nodes'][0]['outgoing'] is not None
        assert after['nodes'][1]['incoming'] is not None
        assert len(after['nodes']) == len(before['nodes'])
        assert not qml_warnings.messages, qml_warnings.messages
    finally:
        window.close()
        backend.shutdown()


# ------------------------------------------------------------------ 7 undo
def test_one_undo_restores_pre_conversion_state(qapp, qml_warnings):
    engine, backend, window = _boot()
    try:
        idx = _make_path(window)
        before = _vector(window, idx)
        qx, qy = _top_mid_point(window, idx)
        _right_click(window, qx, qy)
        menu = _find_obj(window, 'shapeSegmentMenu')
        assert menu.property('visible') is True
        _click_item(window, _action_item(window, 'segmentMenuMakeCurve'))
        _pump(6)
        assert _vector(window, idx) != before, 'conversion must change it'

        QMetaObject.invokeMethod(window, 'undo')
        _pump(8)
        restored = _vector(window, idx)
        assert restored == before, \
            'exactly one undo must restore the pre-conversion vector'
        assert not qml_warnings.messages, qml_warnings.messages
    finally:
        window.close()
        backend.shutdown()
