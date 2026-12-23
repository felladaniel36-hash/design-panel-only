# -*- coding: utf-8 -*-
"""Step 37 — T9 eraser drag-sweep delete (spec T9 "Requested Upgrade").

Baseline: ``grep -r Eraser tests/`` was empty before this file, so no
existing test exercised the Eraser tool — this module is purely additive and
required **zero existing-test adjustments**.

Acceptance coverage (Step 37):
 1. drag across 3 shapes -> exactly those 3 deleted, 4th outside survives
  2. one undo restores all 3 (single record: undo batching)
  3. plain click (<3px) -> clicked object deleted (regression vs the old
     press-to-delete path)
  4. drag touching nothing -> no delete, no undo entry, no leftover box
  5. partial overlap counts, incl. a rotated shape (rotation-aware
     objectPolygon intersection — R5 footprint pattern)
  6. locked/hidden skipped; merged root deletes as one (Step-36 merge
     fixture: two open pen paths -> mergeSelection -> one closed root)
  7. blue sweep box visible during Eraser drag, gone after release
  8. stash proof (procedural): ``git stash -- design_editor/Panel.qml``
     reverts the feature; failures land at the assertions above.

Canvas geometry (measured, layoutMode=Web at default window size): window
offset (41,188), size 606x341 — same basis as probes/step36_audit.py.
All spawn/sweep coordinates below are canvas-local via P(lx,ly).
"""
import json
from pathlib import Path

import pytest
from PySide6.QtCore import (Q_ARG, QEvent, QMetaObject, Q_RETURN_ARG,  # noqa: E402
                            QPointF, QCoreApplication, Qt)
from PySide6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

# Measured canvas geometry (layoutMode Web, default window) — see module doc.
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
    _pump(20)
    window.setProperty('layoutMode', 'Web')
    _pump(6)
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


def _uids(window):
    return {n.get('uid') for n in _nodes(window)}


def _past_len(window):
    v = window.property('past')
    if hasattr(v, 'toVariant'):
        v = v.toVariant()
    return len(v or [])


def _change(window, idx, key, value):
    ret = QMetaObject.invokeMethod(window, 'change',
                                   Q_ARG('QVariant', idx),
                                   Q_ARG('QVariant', key),
                                   Q_ARG('QVariant', value))
    return ret.toVariant() if hasattr(ret, 'toVariant') else ret


def _key(window, k):
    QCoreApplication.sendEvent(
        window, QKeyEvent(QEvent.KeyPress, k, Qt.NoModifier, ''))
    _pump(3)
    QCoreApplication.sendEvent(
        window, QKeyEvent(QEvent.KeyRelease, k, Qt.NoModifier, ''))
    _pump(3)


def _mk_rect(window, lx, ly, w, h):
    """R6 press-drag Rectangle spawn at canvas-local coords; returns (idx, uid)."""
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
    return n0, ns[n0]['uid']


def _pen(window, pts):
    """Pen path: click each canvas-local point, Escape to finish. Returns (idx, uid)."""
    n0 = len(_nodes(window))
    window.setProperty('tool', 'Pen')
    _pump(2)
    for lp in pts:
        p = P(*lp)
        _send(window, QEvent.Type.MouseButtonPress, p,
              Qt.LeftButton, Qt.LeftButton)
        _pump(2)
        _send(window, QEvent.Type.MouseButtonRelease, p,
              Qt.LeftButton, Qt.NoButton)
        _pump(4)
    _key(window, Qt.Key_Escape)
    _pump(6)
    ns = _nodes(window)
    assert len(ns) == n0 + 1, f'pen path failed ({n0}->{len(ns)})'
    return n0, ns[n0]['uid']


def _sweep(window, lp0, lp1, steps=6):
    """Eraser press-drag-release between canvas-local points."""
    window.setProperty('tool', 'Eraser')
    _pump(4)
    p0, p1 = P(*lp0), P(*lp1)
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


def _click(window, lp):
    """Eraser plain click (<3px: press + release at the same point)."""
    window.setProperty('tool', 'Eraser')
    _pump(4)
    p = P(*lp)
    _send(window, QEvent.Type.MouseButtonPress, p,
          Qt.LeftButton, Qt.LeftButton)
    _pump(3)
    _send(window, QEvent.Type.MouseButtonRelease, p,
          Qt.LeftButton, Qt.NoButton)
    _pump(6)


def _frame(window):
    for o in _walk(window.contentItem()):
        try:
            if o.property('objectName') == 'crop-frame':
                return o
        except RuntimeError:
            continue
    return None


def _merge(window, idx_a, idx_b):
    window.setProperty('tool', 'Select')
    _pump(3)
    window.setProperty('selection', [idx_a, idx_b])
    window.setProperty('selectedShape', idx_a)
    _pump(3)
    QMetaObject.invokeMethod(window, 'mergeSelection')
    _pump(8)


# ---------------------------------------------------------------- tests

def test_sweep_erases_exactly_the_touched_shapes(win, qml_warnings):
    """T9-1: drag across 3 shapes deletes exactly those 3; the 4th survives.

    Pre-fix (Panel.qml reverted): the press starts on empty canvas, the move
    draws no box and release has no Eraser branch -> nothing is deleted, so
    the 'A/B/C gone' assertion below is the first failure."""
    a_i, a = _mk_rect(win, 40, 60, 60, 40)
    b_i, b = _mk_rect(win, 130, 60, 60, 40)
    c_i, c = _mk_rect(win, 220, 60, 60, 40)
    d_i, d = _mk_rect(win, 430, 60, 60, 40)  # far outside the sweep box
    before = _uids(win)

    _sweep(win, (20, 45), (340, 115))

    after = _uids(win)
    gone = before - after
    assert gone == {a, b, c}, (
        f'sweep must delete exactly the 3 touched shapes; '
        f'wrongly deleted={sorted(map(str, gone - {a, b, c}))} '
        f'missing={sorted(map(str, {a, b, c} - gone))}')
    assert d in after, 'the 4th shape outside the box must survive'


def test_one_undo_restores_the_whole_sweep_single_record(win, qml_warnings):
    """T9-2: sweep records ONE undo entry; one undo restores all 3 shapes.

    Pre-fix: no sweep happens, so past_len does not grow by 1 here and the
    batching assertion fails first."""
    _mk_rect(win, 40, 170, 60, 40)
    _mk_rect(win, 130, 170, 60, 40)
    _mk_rect(win, 220, 170, 60, 40)
    pre_sweep = _nodes(win)
    pre_tuples = {(n['kind'], n['sx'], n['sy'], n['sw'], n['sh'])
                  for n in pre_sweep}
    past_before = _past_len(win)

    _sweep(win, (20, 160), (340, 225))

    assert _past_len(win) == past_before + 1, (
        f'sweep must push exactly one undo record '
        f'(past {past_before} -> {_past_len(win)})')

    QMetaObject.invokeMethod(win, 'undo')
    _pump(8)
    assert _past_len(win) == past_before, 'undo must pop the sweep record'
    post = _nodes(win)
    post_tuples = {(n['kind'], n['sx'], n['sy'], n['sw'], n['sh'])
                   for n in post}
    missing = pre_tuples - post_tuples
    assert not missing, (
        f'one undo must restore all swept shapes; still missing {missing}')


def test_plain_click_under_threshold_deletes_the_clicked_object(win, qml_warnings):
    """T9-3 (regression): a plain click (<3px, no box) deletes the shape
    that was armed on press — same outcome as the old press-to-delete path.

    This passes both pre- and post-fix (it pins that the refactor kept the
    click behaviour intact)."""
    idx, uid = _mk_rect(win, 40, 290, 60, 36)
    before = _uids(win)
    assert uid in before

    _click(win, (70, 308))  # centre of the spawned box

    after = _uids(win)
    assert uid not in after, 'click under the 3px threshold must delete the hit'
    assert before - after == {uid}, 'click must delete exactly one shape'


def test_drag_over_empty_space_deletes_nothing(win, qml_warnings):
    """T9-4: sweep over empty canvas -> no delete, no undo entry, no box.

    Guards the phantom (R6-style): past must not grow and the blue frame
    must not be left visible. Passes pre-fix too (negative guard)."""
    _mk_rect(win, 40, 290, 60, 36)  # keep a shape around as a control
    uids_before = _uids(win)
    past_before = _past_len(win)

    _sweep(win, (340, 305), (570, 335))

    assert _uids(win) == uids_before, 'empty sweep must not delete anything'
    assert _past_len(win) == past_before, (
        f'empty sweep must not push an undo record '
        f'(past {past_before} -> {_past_len(win)})')
    frame = _frame(win)
    assert frame is not None, 'crop-frame must exist'
    assert not frame.property('visible'), 'sweep box must be gone after release'


def test_partial_overlap_counts_including_a_rotated_shape(win, qml_warnings):
    """T9-5: partial touch counts; rotation-aware (R5 footprint pattern).

    The sweep box sits ABOVE F's unrotated bounding box and only clips the
    top corner of F rotated 45deg — a bbox-only implementation would miss it.
    G is a non-rotated control outside the box and must survive.
    Pre-fix: nothing is deleted -> 'F gone' fails."""
    f_i, f_uid = _mk_rect(win, 120, 250, 80, 50)
    _change(win, f_i, 'angle', 45)
    _pump(4)
    g_i, g_uid = _mk_rect(win, 240, 250, 60, 40)
    before = _uids(win)

    # (130,220)-(190,244): strictly above the unrotated box (top >= 248
    # after grid snap) but over the diamond's top corner (~(151,228)).
    _sweep(win, (130, 220), (190, 244))

    after = _uids(win)
    assert f_uid not in after, (
        'rotated shape must be deleted: partial overlap with the 45deg '
        'footprint counts')
    assert g_uid in after, 'control shape outside the box must survive'
    assert before - after == {f_uid}, 'exactly the rotated shape may be deleted'


def test_locked_and_hidden_are_skipped_merged_root_deletes_as_one(win, qml_warnings):
    """T9-6: locked/hidden skipped; a merged root is deleted as one unit.

    Uses the Step-36 merge fixture (two open 3-point pen paths ->
    mergeSelection -> one closed root) and the Step-36 locked/hidden model
    roles. Pre-fix: sweep does nothing -> 'J gone' fails."""
    h_i, h_uid = _mk_rect(win, 40, 60, 60, 40)    # will be locked
    i_i, i_uid = _mk_rect(win, 130, 60, 60, 40)   # will be hidden
    j_i, j_uid = _mk_rect(win, 220, 60, 60, 40)   # normal -> must be deleted
    _change(win, h_i, 'locked', True)
    _change(win, i_i, 'hidden', True)
    _pump(4)

    _sweep(win, (20, 45), (340, 115))

    after = _uids(win)
    assert h_uid in after, 'locked shape must be skipped'
    assert i_uid in after, 'hidden shape must be skipped'
    assert j_uid not in after, 'unlocked/unhidden shape in the box must go'

    # --- merged root (Step-36 merge fixture: two open paths forming a loop) ---
    n0 = len(_nodes(win))
    p1_i, p1 = _pen(win, [(340, 140), (430, 140), (430, 205)])
    p2_i, p2 = _pen(win, [(430, 205), (340, 205), (340, 140)])
    _merge(win, p1_i, p2_i)
    post = _nodes(win)
    assert len(post) == n0 + 1, (
        f'merge fixture must collapse 2 loop-forming paths into 1 '
        f'(expected {n0 + 1} shapes, got {len(post)})')
    # merged product = the closed loop (same finder as the Step-36 probe)
    tgt = None
    for k, o in enumerate(post):
        v = o.get('vector')
        if isinstance(v, str) and v:
            try:
                vv = json.loads(v)
                if vv.get('closed') and len(vv.get('nodes', [])) >= 4:
                    tgt = k
            except Exception:
                pass
    assert tgt is not None, 'merge must produce a closed >=4-node loop'
    merged_uid = post[tgt]['uid']
    post_count = len(post)

    _sweep(win, (330, 130), (445, 300))

    after_merge_sweep = _nodes(win)
    assert merged_uid not in _uids(win), 'merged root must be deleted'
    assert len(after_merge_sweep) == post_count - 1, (
        f'merged root must delete as ONE unit '
        f'({post_count} -> {len(after_merge_sweep)})')


def test_blue_sweep_box_visible_during_drag_gone_after_release(win, qml_warnings):
    """T9-7: the blue highlight box shows during an Eraser drag and is gone
    after release (no phantom). Reuses the marquee activeBox visual.

    Pre-fix: no box is ever drawn for Eraser -> the mid-drag visibility
    assertion fails first."""
    window = win
    window.setProperty('tool', 'Eraser')
    _pump(4)
    p0, p1 = P(460, 240), P(580, 300)
    _send(window, QEvent.Type.MouseButtonPress, p0,
          Qt.LeftButton, Qt.LeftButton)
    _pump(3)
    # one move -> past the 3px threshold -> box must appear
    _send(window, QEvent.Type.MouseMove,
          (p0[0] + (p1[0] - p0[0]) / 6, p0[1] + (p1[1] - p0[1]) / 6),
          Qt.LeftButton, Qt.LeftButton)
    _pump(4)

    frame = _frame(window)
    assert frame is not None, 'crop-frame must exist'
    assert frame.property('visible'), (
        'blue box must be visible during an Eraser drag')
    color = frame.property('color')
    # Qt parses 8-digit hex as #AARRGGBB: "#182289ee" = RGB #2289EE @ alpha 0x18
    assert (color.red(), color.green(), color.blue()) == (0x22, 0x89, 0xEE), (
        'box must reuse the marquee blue fill #182289ee '
        f'(RGB #2289ee), got {color.name()}')
    assert frame.property('width') > 0 and frame.property('height') > 0, (
        'box must have a non-zero size while dragging')

    for k in range(2, 7):
        _send(window, QEvent.Type.MouseMove,
              (p0[0] + (p1[0] - p0[0]) * k / 6, p0[1] + (p1[1] - p0[1]) * k / 6),
              Qt.LeftButton, Qt.LeftButton)
        _pump(2)
    _send(window, QEvent.Type.MouseButtonRelease, p1,
          Qt.LeftButton, Qt.NoButton)
    _pump(6)

    assert not frame.property('visible'), (
        'box must be gone after release (no phantom)')
    assert not qml_warnings.messages, qml_warnings.messages
