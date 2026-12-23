# -*- coding: utf-8 -*-
"""Step 41 (spec T12) — preserve the pending crop marquee across tool switches.

``onToolChanged`` used to null ``pendingCrop`` unconditionally, so Crop ->
Hand destroyed a sticky marquee (Step-36 GAP #3, probe UNMET). The build
(owner ruling B: general stash + conftest per-test hygiene) moves the box
into ``pendingCropStash`` on any leave-Crop and moves it back — consuming
the stash — on Crop re-entry, so an already-applied box can never
resurrect.

Tests (stash-proofed — with Panel.qml reverted they fail at the
stash/restore assertions):
  1. stage -> Hand -> Crop: box restored value-equal (incl. mode), frame +
     floating bar visible again; gone while away
  2. end-to-end: after return, bar Apply clips correctly (0.25 inset)
  3. move semantics: restore consumes the stash — apply -> leave -> return
     -> no stale box (the sequence that fails with copy semantics)
  4. Escape after return cancels normally
  5. Hand drag while pending leaves data intact; selection survives (T12);
     selectedNodes still cleared (existing cleanup)
  6. other tool-switch cleanups still run (penPoints/segmentStatus/
     manualMergeIds/selectedNodes) while the stash is preserved
  7. non-composable restore re-fires the 38c hint and keeps Apply disabled

Cross-test hygiene: tests/conftest.py now resets pendingCrop +
pendingCropStash after every test (owner ruling B) — the old unconditional
null used to provide that implicitly.
"""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

pytest.importorskip('PySide6')

from PySide6.QtCore import (QEvent, QMetaObject, Q_RETURN_ARG,  # noqa: E402
                            QCoreApplication, QPointF, Qt)
from PySide6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402

# Measured canvas geometry (layoutMode Web, default window) — same as 38a.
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


def _key(window, k):
    QCoreApplication.sendEvent(
        window, QKeyEvent(QEvent.KeyPress, k, Qt.NoModifier, ''))
    _pump(3)
    QCoreApplication.sendEvent(
        window, QKeyEvent(QEvent.KeyRelease, k, Qt.NoModifier, ''))
    _pump(3)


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


def _hand_drag(window, lp0, lp1, steps=5):
    """Hand-tool press-drag-release between canvas-local points (a pan)."""
    window.setProperty('tool', 'Hand')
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


def _click_item(window, item):
    """Press+release at the item's centre in scene coords."""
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


def _bar(window):
    """The floating bar, only while actually visible."""
    b = _find_by_name(window, 'cropActionBar')
    if b is None:
        return None
    try:
        return b if b.isVisible() else None
    except RuntimeError:
        return None


def _frame(window):
    return _find_by_name(window, 'crop-frame')


def _box(window, prop='pendingCrop'):
    """A crop box property as a dict, or None."""
    v = window.property(prop)
    if v is None:
        return None
    if hasattr(v, 'toVariant'):
        v = v.toVariant()
    if isinstance(v, dict):
        return v
    return v or None


def _pending(window):
    return _box(window, 'pendingCrop')


def _stash(window):
    return _box(window, 'pendingCropStash')


def _set_box(window, box):
    window.setProperty('pendingCrop', dict(box))
    _pump(4)


def _as_list(v):
    v = v.toVariant() if hasattr(v, 'toVariant') else v
    return list(v or [])


def _clips(window, idx):
    n = _nodes(window)[idx]
    return tuple(float(n.get(k) or 0) for k in
                 ('clipL', 'clipT', 'clipR', 'clipB'))


def _go(window, tool):
    window.setProperty('tool', tool)
    _pump(5)


def _stage(window, box, tool='Crop'):
    """Enter tool and stage a pending marquee directly (38a contract)."""
    _go(window, tool)
    _set_box(window, box)


# ------------------------------------------------------------------ tests
def test_marquee_restored_on_crop_reentry(win, qml_warnings):
    """T41-1: leave Crop with a marquee -> stash; re-enter -> restored
    value-equal (incl. 38c mode), frame + floating bar visible again."""
    box = {'sx': 0.42, 'sy': 0.33, 'sw': 0.2, 'sh': 0.15, 'mode': 'Out'}
    win.setProperty('selectedShape', -1)
    win.setProperty('selection', [])
    _stage(win, box)
    assert _pending(win) == box

    _go(win, 'Hand')
    assert _pending(win) is None, 'leave must move the box out of pending'
    assert _stash(win) == box, 'leave must MOVE the box into the stash'
    assert _bar(win) is None, 'bar hidden while away'
    assert not _frame(win).isVisible(), 'frame hidden while away'

    _go(win, 'Crop')
    assert _stash(win) is None, 'restore must CONSUME the stash (move)'
    assert _pending(win) == box, 'box restored value-equal'
    assert _pending(win)['mode'] == 'Out', '38c mode survives the hop'
    assert _bar(win) is not None, 'floating bar visible again'
    assert _frame(win).isVisible(), 'frame visible again'
    assert not qml_warnings.messages, qml_warnings.messages


def test_apply_after_return_clips_correctly(win, qml_warnings):
    """T41-2: end-to-end — after the round trip the bar Apply clips the
    selected node by the box (0.25 inset on every side) and clears."""
    idx = _mk_rect(win, 140, 120, 90, 70)
    win.setProperty('selection', [idx])
    win.setProperty('selectedShape', idx)
    _go(win, 'Crop')
    n = _nodes(win)[idx]
    box = {'sx': n['sx'] + 0.25 * n['sw'], 'sy': n['sy'] + 0.25 * n['sh'],
           'sw': 0.5 * n['sw'], 'sh': 0.5 * n['sh'], 'mode': 'In'}
    _set_box(win, box)

    _go(win, 'Hand')
    _go(win, 'Crop')
    assert _pending(win) == box, 'box must be restored before Apply'
    btn = _find_by_name(win, 'cropBarApply')
    assert btn is not None and btn.property('enabled'), \
        'composable Apply must be enabled after restore'
    _click_item(win, btn)
    _pump(6)
    assert _pending(win) is None, 'Apply clears pendingCrop'
    assert _bar(win) is None, 'bar gone after Apply'
    clips = _clips(win, idx)
    for c in clips:
        assert c == pytest.approx(0.25, abs=1e-9), \
            f'clip {c} must be the 0.25 inset, got {clips}'
    assert not qml_warnings.messages, qml_warnings.messages


def test_restore_consumes_stash_no_resurrection(win, qml_warnings):
    """T41-3: move semantics — apply -> leave -> return must NOT resurrect
    the already-applied box (copy semantics would fail here)."""
    box = {'sx': 0.4, 'sy': 0.3, 'sw': 0.2, 'sh': 0.2, 'mode': 'In'}
    _stage(win, box)
    _go(win, 'Hand')
    _go(win, 'Crop')
    assert _pending(win) == box, 'first return restores'
    assert _stash(win) is None, 'stash consumed on restore'

    QMetaObject.invokeMethod(win, 'applyCrop')
    _pump(6)
    assert _pending(win) is None, 'apply clears pending'

    _go(win, 'Hand')
    _go(win, 'Crop')
    assert _pending(win) is None, \
        'an applied box must not resurrect on a later Crop re-entry'
    assert _stash(win) is None
    assert not qml_warnings.messages, qml_warnings.messages


def test_escape_after_return_cancels(win, qml_warnings):
    """T41-4: Escape still cancels a restored marquee normally."""
    box = {'sx': 0.3, 'sy': 0.3, 'sw': 0.25, 'sh': 0.2}
    _stage(win, box)
    _go(win, 'Hand')
    _go(win, 'Crop')
    assert _pending(win) == box, 'restored before Escape'

    _key(win, Qt.Key_Escape)
    assert _pending(win) is None, 'Escape cancels the restored box'
    assert _stash(win) is None
    assert not qml_warnings.messages, qml_warnings.messages


def test_hand_drag_keeps_marquee_and_selection(win, qml_warnings):
    """T41-5: a Hand drag (the T12 pan case) leaves the stashed data and
    the selection intact; on return the box comes back and the existing
    selectedNodes cleanup has still run."""
    idx = _mk_rect(win, 200, 150, 80, 60)
    win.setProperty('selection', [idx])
    win.setProperty('selectedShape', idx)
    box = {'sx': 0.35, 'sy': 0.3, 'sw': 0.3, 'sh': 0.25, 'mode': 'In'}
    _stage(win, box)
    win.setProperty('selectedNodes', [0, 1])
    _pump(3)

    _hand_drag(win, (430, 60), (470, 90))  # sets tool=Hand and pans
    _pump(4)
    assert _stash(win) == box, 'Hand drag must leave the stashed data intact'
    assert _as_list(win.property('selection')) == [idx], \
        'selection survives the tool switch (T12)'
    assert _as_list(win.property('selectedNodes')) == [], \
        'existing selectedNodes cleanup still runs'

    _go(win, 'Crop')
    assert _pending(win) == box, 'marquee restored after the pan'
    assert _as_list(win.property('selection')) == [idx]
    assert not qml_warnings.messages, qml_warnings.messages


def test_other_tool_switch_cleanups_still_run(win, qml_warnings):
    """T41-6: the stash rides along with — and does not disable — the other
    onToolChanged cleanups (pen finish, segment status, manual merge)."""
    box = {'sx': 0.25, 'sy': 0.25, 'sw': 0.3, 'sh': 0.3}
    _stage(win, box)
    win.setProperty('selectedNodes', [0, 1])
    win.setProperty('penPoints', [[0, 0, 0, 0]])
    win.setProperty('segmentStatus', 'x')
    win.setProperty('manualMergeIds', ['a'])
    _pump(3)

    _go(win, 'Select')
    assert _as_list(win.property('selectedNodes')) == []
    assert _as_list(win.property('penPoints')) == []
    assert win.property('segmentStatus') == ''
    assert _as_list(win.property('manualMergeIds')) == []
    assert _stash(win) == box, 'stash preserved while other cleanups run'

    _go(win, 'Crop')
    assert _pending(win) == box, 'restore still works after the cleanups'
    assert not qml_warnings.messages, qml_warnings.messages


def test_non_composable_restore_refires_hint(win, qml_warnings):
    """T41-7 (report confirmation): restoring a non-composable box re-fires
    the 38c hint via onPendingCropChanged and keeps bar Apply disabled."""
    win.setProperty('selectedShape', -1)
    win.setProperty('selection', [])
    far = {'sx': 0.02, 'sy': 0.02, 'sw': 0.05, 'sh': 0.05, 'mode': 'In'}
    _stage(win, far)
    # isolate the re-fire: clear whatever the initial staging posted
    win.setProperty('exportMessage', '')
    _pump(2)

    _go(win, 'Hand')
    assert _stash(win) == far
    _go(win, 'Crop')
    assert _pending(win) == far, 'non-composable box still restores'
    assert 'no selected object can be cropped' in str(
        win.property('exportMessage')), \
        '38c hint must re-fire on restore of a non-composable box'
    btn = _find_by_name(win, 'cropBarApply')
    assert btn is not None and btn.property('enabled') is False, \
        'Apply stays disabled for a non-composable restore'
    assert not qml_warnings.messages, qml_warnings.messages
