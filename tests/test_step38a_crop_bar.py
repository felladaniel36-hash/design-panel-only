# -*- coding: utf-8 -*-
"""Step 38a — floating Crop action bar (spec T8 part 1; AC1 amended).

AC1 (amended by the owner this session): the pop-up appears only when a crop
target exists — bound to ``pendingCrop``, which the release gate already
requires; a targetless marquee remains a silent no-op. The Step-36 AC1 UNMET
closes via this amendment.

Tests (stash-proofed — with Panel.qml reverted, failures land at the feature
assertions listed per test):
  1. bar visible iff pendingCrop set (targetless drag -> no bar, amended-AC1 pin)
  2. anchoring: above when there is room; flips below near the top edge;
     beside + clamped on-screen when neither fits (3 box placements)
  3. bar Apply -> clip applied, pendingCrop cleared, frame and bar gone
  4. bar Cancel == Escape -> pending cleared, clip values unchanged
  5. property-bar Apply still works alongside the bar (dual path; Step-30
     file also re-run untouched-green in the battery)
  6. phantom pin: no bar left after apply / cancel / tool switch
  7. stash proof (procedural)

Canvas geometry (measured, layoutMode=Web at default window): the design
item's scene rect is (41,188) 606x341 — at the default view it equals the
visible viewport (design.clip:true makes it the hard on-screen limit).
"""
import pytest
from PySide6.QtCore import (QEvent, QMetaObject, Q_RETURN_ARG,  # noqa: E402
                            QPointF, QCoreApplication, Qt)
from PySide6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402

# Measured canvas geometry (layoutMode Web, default window).
CX, CY, CW, CH = 41, 188, 606, 341
EPS = 1.5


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


def _crop_drag(window, lp0, lp1, steps=6):
    """Crop-tool press-drag-release between canvas-local points."""
    window.setProperty('tool', 'Crop')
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
    """Press+release at the item's centre in scene coords (button-click contract)."""
    c = item.mapToItem(window.contentItem(), item.width() / 2, item.height() / 2)
    pt = (c.x(), c.y())
    _send(window, QEvent.Type.MouseButtonPress, pt,
          Qt.LeftButton, Qt.LeftButton)
    _pump(2)
    _send(window, QEvent.Type.MouseButtonRelease, pt,
          Qt.LeftButton, Qt.NoButton)
    _pump(6)


def _find_by_name(window, name, root=None):
    for o in _walk(root if root is not None else window.contentItem()):
        try:
            if o.property('objectName') == name:
                return o
        except RuntimeError:
            continue
    return None


def _find_by_text(window, text):
    for o in _walk(window.contentItem()):
        try:
            if o.property('text') == text:
                return o
        except RuntimeError:
            continue
    return None


def _bar(window):
    """The floating bar, but only while it is actually visible (the item
    itself is always in the tree; `visible` is what pendingCrop drives)."""
    b = _find_by_name(window, 'cropActionBar')
    if b is None:
        return None
    try:
        return b if b.isVisible() else None
    except RuntimeError:
        return None


def _frame(window):
    return _find_by_name(window, 'crop-frame')


def _pending(window):
    """pendingCrop as a dict, or None."""
    v = window.property('pendingCrop')
    if v is None:
        return None
    if hasattr(v, 'toVariant'):
        v = v.toVariant()
    if isinstance(v, dict):
        return v
    return v or None


def _set_pending(window, sx, sy, sw, sh):
    window.setProperty('pendingCrop', {'sx': sx, 'sy': sy, 'sw': sw, 'sh': sh})
    _pump(4)


def _clips(window, idx):
    n = _nodes(window)[idx]
    return tuple(float(n.get(k) or 0) for k in
                 ('clipL', 'clipT', 'clipR', 'clipB'))


def _design_item(window):
    """The canvas item: the unique item carrying the pointer's wasSelected prop."""
    for o in _walk(window.contentItem()):
        try:
            if o.property('wasSelected') is not None:
                return o
        except (RuntimeError, AttributeError):
            continue
    raise AssertionError('design/canvas item not found')


def _scene_rect(window, item):
    tl = item.mapToItem(window.contentItem(), 0, 0)
    br = item.mapToItem(window.contentItem(), item.width(), item.height())
    return (tl.x(), tl.y(), br.x(), br.y())


def _design_rect(window):
    return _scene_rect(window, _design_item(window))


def _box_scene(window, p):
    """pendingCrop dict -> box rect in scene coords."""
    dx0, dy0, dx1, dy1 = _design_rect(window)
    dw, dh = dx1 - dx0, dy1 - dy0
    return (dx0 + p['sx'] * dw, dy0 + p['sy'] * dh,
            dx0 + (p['sx'] + p['sw']) * dw, dy0 + (p['sy'] + p['sh']) * dh)


def _assert_in(rect, bounds, tag):
    assert (rect[0] >= bounds[0] - EPS and rect[1] >= bounds[1] - EPS and
            rect[2] <= bounds[2] + EPS and rect[3] <= bounds[3] + EPS), (
        f'{tag}: bar scene rect {tuple(round(v, 1) for v in rect)} must stay '
        f'within the viewport {bounds}')


# ---------------------------------------------------------------- tests

def test_bar_visible_iff_pending_crop(win, qml_warnings):
    """T38a-1: targetless drag -> no pendingCrop, no bar (amended AC1);
    drag over a target -> pendingCrop set, bar appears.
    Pre-fix: the 'bar must appear' assert fails first."""
    _crop_drag(win, (350, 250), (500, 320))  # empty canvas, no target
    assert _pending(win) is None, (
        'targetless marquee must remain a silent no-op (no pendingCrop)')
    assert _bar(win) is None, 'amended AC1: no bar without a crop target'

    _mk_rect(win, 40, 60, 60, 40)
    _crop_drag(win, (60, 80), (110, 115))  # press on the shape, drag
    assert _pending(win) is not None, 'crop drag over a target must set pendingCrop'
    assert _bar(win) is not None, 'bar must appear when pendingCrop is set'


def test_bar_anchors_above_below_and_clamps(win, qml_warnings):
    """T38a-2: three box placements — above when there is room, flips below
    near the top edge, beside + clamped on-screen when neither fits.
    Pre-fix: the first `_bar(win)` is None -> fails at the not-None assert."""
    bounds = _design_rect(win)

    # A: room above -> bar sits above the box
    _set_pending(win, 0.30, 0.40, 0.20, 0.20)
    bar = _bar(win)
    assert bar is not None, 'bar must be visible for placement A'
    br = _scene_rect(win, bar)
    bs = _box_scene(win, _pending(win))
    _assert_in(br, bounds, 'placement A (above)')
    assert br[3] <= bs[1] + EPS, (
        f'placement A: bar must sit above the box '
        f'(bar bottom {br[3]:.1f} vs box top {bs[1]:.1f})')

    # B: box at the top edge -> above would clip -> flips below
    _set_pending(win, 0.30, 0.0, 0.20, 0.10)
    bar = _bar(win)
    assert bar is not None, 'bar must be visible for placement B'
    br = _scene_rect(win, bar)
    bs = _box_scene(win, _pending(win))
    _assert_in(br, bounds, 'placement B (below)')
    assert br[1] >= bs[3] - EPS, (
        f'placement B: bar must flip below the box '
        f'(bar top {br[1]:.1f} vs box bottom {bs[3]:.1f})')

    # C: full-height box at the right -> neither above nor below fits ->
    # beside (right), clamped so it never leaves the viewport
    _set_pending(win, 0.55, 0.0, 0.45, 1.0)
    bar = _bar(win)
    assert bar is not None, 'bar must be visible for placement C'
    br = _scene_rect(win, bar)
    bs = _box_scene(win, _pending(win))
    _assert_in(br, bounds, 'placement C (beside+clamped)')
    assert br[3] > bs[1] + EPS, 'placement C must not take the above branch'
    assert br[1] < bs[3] - EPS, 'placement C must not take the below branch'


def test_bar_apply_clips_and_clears_everything(win, qml_warnings):
    """T38a-3: bar Apply -> same path as the property-bar Apply (applyCrop):
    clip applied to the shape the box cuts, shape outside the box untouched,
    pendingCrop cleared, frame and bar gone (2 selected -> no default box).
    Pre-fix: the cropBarApply lookup fails first."""
    win.setProperty('tool', 'Crop')
    _pump(3)
    i2, _ = _mk_rect(win, 40, 170, 60, 40)
    i3, _ = _mk_rect(win, 130, 170, 60, 40)
    win.setProperty('tool', 'Crop')  # _mk_rect switched tools
    _pump(3)
    win.setProperty('selection', [i2, i3])
    win.setProperty('selectedShape', i3)
    _pump(3)
    clips2_before = _clips(win, i2)
    clips3_before = _clips(win, i3)
    _set_pending(win, 0.0, 0.0, 70 / 606, 1.0)  # box x 0..70 cuts rect 2 only

    bar = _bar(win)
    assert bar is not None, 'bar must be visible with pendingCrop'
    apply_btn = _find_by_name(win, 'cropBarApply', bar)
    assert apply_btn is not None, 'bar Apply button missing'
    _click_item(win, apply_btn)
    _pump(6)

    assert _pending(win) is None, 'Apply must clear pendingCrop'
    assert _bar(win) is None, 'bar must be gone after Apply'
    clips2 = _clips(win, i2)
    assert clips2[2] > clips2_before[2], (
        f'shape cut by the box must get its right clip applied '
        f'({clips2_before} -> {clips2})')
    assert _clips(win, i3) == clips3_before, (
        'shape outside the box must keep its clip values')
    frame = _frame(win)
    assert frame is not None, 'crop-frame must exist'
    assert not frame.property('visible'), (
        'frame must be gone after Apply (two selected -> no default box)')


def test_bar_cancel_equals_escape(win, qml_warnings):
    """T38a-4: bar Cancel ≡ Escape — pendingCrop cleared, clip values
    unchanged. Pre-fix: the cropBarCancel lookup fails first."""
    win.setProperty('tool', 'Crop')
    _pump(3)
    i4, _ = _mk_rect(win, 40, 290, 60, 36)
    win.setProperty('tool', 'Crop')  # _mk_rect switched tools (Escape gate)
    _pump(3)
    before = _clips(win, i4)

    _set_pending(win, 0.1, 0.1, 0.2, 0.2)
    bar = _bar(win)
    assert bar is not None, 'bar must be visible with pendingCrop'
    cancel_btn = _find_by_name(win, 'cropBarCancel', bar)
    assert cancel_btn is not None, 'bar Cancel button missing'
    _click_item(win, cancel_btn)
    _pump(6)
    assert _pending(win) is None, 'Cancel must clear pendingCrop'
    assert _bar(win) is None, 'bar must be gone after Cancel'
    assert _clips(win, i4) == before, 'Cancel must not change clip values'

    _set_pending(win, 0.1, 0.1, 0.2, 0.2)
    assert _bar(win) is not None, 'bar must reappear for the Escape leg'
    _key(win, Qt.Key_Escape)
    assert _pending(win) is None, 'Escape must clear pendingCrop'
    assert _bar(win) is None, 'bar must be gone after Escape'
    assert _clips(win, i4) == before, 'Escape must not change clip values'


def test_property_bar_apply_still_works_alongside_bar(win, qml_warnings):
    """T38a-5 (dual path): the property-bar 'Apply crop' button keeps working
    while the floating bar is present; clicking it applies and clears both.
    Pre-fix: fails at the floating-bar coexistence assert (the property-bar
    leg itself is also pinned untouched-green by Step-30 in the battery)."""
    win.setProperty('tool', 'Crop')
    _pump(3)
    i5, _ = _mk_rect(win, 240, 250, 60, 40)
    win.setProperty('tool', 'Crop')  # _mk_rect switched tools (Apply visible: tool==Crop)
    _pump(3)
    win.setProperty('selection', [i5])
    win.setProperty('selectedShape', i5)
    _pump(3)
    before = _clips(win, i5)
    # box x 200..270 cuts rect 5 (240..300)
    _set_pending(win, 200 / 606, 0.0, 70 / 606, 1.0)

    prop_btn = _find_by_text(win, 'Apply crop')
    assert prop_btn is not None, 'property-bar Apply button missing'
    assert prop_btn.property('enabled') is True, 'property-bar Apply must be enabled'
    assert _bar(win) is not None, (
        'floating bar must coexist with the property-bar Apply (dual path)')

    _click_item(win, prop_btn)
    _pump(6)
    assert _pending(win) is None, 'property-bar Apply must clear pendingCrop'
    assert _bar(win) is None, 'bar must be gone after the property-bar Apply'
    after = _clips(win, i5)
    assert after[2] > before[2], (
        f'property-bar Apply must still clip the shape ({before} -> {after})')


def test_no_stray_bar_after_apply_cancel_or_tool_switch(win, qml_warnings):
    """T38a-6 (phantom pin): the bar appears with pendingCrop and is gone
    after Cancel, after a tool switch (onToolChanged nulls pendingCrop) and
    after Apply. Pre-fix: fails at the first 'must appear' assert."""
    win.setProperty('tool', 'Crop')
    _pump(3)

    _set_pending(win, 0.3, 0.4, 0.2, 0.2)
    assert _bar(win) is not None, 'bar must appear with pendingCrop'
    cancel_btn = _find_by_name(win, 'cropBarCancel', _bar(win))
    assert cancel_btn is not None, 'bar Cancel button missing'
    _click_item(win, cancel_btn)
    assert _bar(win) is None, 'no stray bar after Cancel'

    _set_pending(win, 0.3, 0.4, 0.2, 0.2)
    assert _bar(win) is not None, 'bar must reappear with pendingCrop'
    win.setProperty('tool', 'Select')
    _pump(4)
    assert _pending(win) is None, 'tool switch must null pendingCrop'
    assert _bar(win) is None, 'no stray bar after a tool switch'

    win.setProperty('tool', 'Crop')
    _pump(3)
    # Step 38c (D1): spawn inside the 0..70 crop strip so the Apply leg is
    # composable (the old x=400 spawn sat outside the box → Apply disabled).
    i6, _ = _mk_rect(win, 50, 60, 60, 40)
    win.setProperty('tool', 'Crop')  # _mk_rect switched tools
    _pump(3)
    win.setProperty('selection', [i6])
    win.setProperty('selectedShape', i6)
    _pump(3)
    _set_pending(win, 0.0, 0.0, 70 / 606, 1.0)
    assert _bar(win) is not None, 'bar must reappear for the Apply leg'
    apply_btn = _find_by_name(win, 'cropBarApply', _bar(win))
    assert apply_btn is not None, 'bar Apply button missing'
    _click_item(win, apply_btn)
    _pump(6)
    assert _pending(win) is None, 'Apply must clear pendingCrop'
    assert _bar(win) is None, 'no stray bar after Apply'
    assert not qml_warnings.messages, qml_warnings.messages
