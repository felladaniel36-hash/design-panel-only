# -*- coding: utf-8 -*-
"""Step 38c (T8) — In/Out crop modes: render-time mask + selector + composable guard.

The 8 mandatory items (probe §5):
  1. Out ring pixel probe — grabWindow: outside the box survives, inside is
     background (the keep-region is the node box minus the marquee rect).
  2. record asserts — clip fields computed from the box + ``cropMode: "Out"``.
  3. Out guards — rotated/Text skip; Out-on-clipped skip; In-on-Out skip.
  4. fresh-session ``nodes()`` includes ``cropMode`` (R2) — first append fills
     it (tools.js defaults), and the load path (restore -> Tools.copy) fills
     or preserves it.
  5. round-trip — Out survives save/load; In stays off disk (absent == "In");
     save->load->save is byte-identical (fixture-equivalent canonical doc).
  6. export parity — emit Out -> ``clip-path:polygon(evenodd, ...)`` with the
     four inner coords; In -> unchanged inset branch (render golden hashes
     are never touched — checked by the battery as a clean git status).
  7. chrome mirror + JS Out cases — extended in test_step21_guards.py (Out
     tokens on both sides) and tests/js/crop_bounds.test.js (+3 tests).
  8. selector lifecycle — visible iff the bar is up; toggle flips mode with
     active styling; the four exit ramps leave no residue; default In per
     gesture (D3).
  + D1 disable tests — non-composable -> bar Apply + property Apply + Return
    all disabled + hint posted; partial-composable -> enabled, and only the
    eligible subset crops.
  + stash proof (procedural; see the report).

Run with ``QT_QPA_PLATFORM=offscreen pytest`` (set here too).
"""
import json
import os
from pathlib import Path

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
pytest.importorskip('PySide6')

from PySide6.QtCore import Q_ARG, QMetaObject, Q_RETURN_ARG, Qt  # noqa: E402

from tests.test_step38a_crop_bar import (  # noqa: E402
    P, _bar, _click_item, _crop_drag, _find_by_name, _key, _mk_rect,
    _nodes, _pending, _pump, _set_pending)
from tests.test_step30_crop import (  # noqa: E402
    _apply_button, _blue_in, _fill_blue, _return_shortcut)

ROOT = Path(__file__).resolve().parents[1]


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


def _change(window, idx, key, value):
    ret = QMetaObject.invokeMethod(window, 'change',
                                   Q_ARG('QVariant', idx),
                                   Q_ARG('QVariant', key),
                                   Q_ARG('QVariant', value))
    return ret.toVariant() if hasattr(ret, 'toVariant') else ret


def _apply_direct(window):
    """Invoke applyCrop() directly — the guard tests need the function to run
    even when D1 has disabled the buttons (the skip lives inside applyCrop)."""
    QMetaObject.invokeMethod(window, 'applyCrop')
    _pump(6)


def _set_pending_mode(window, sx, sy, sw, sh, mode):
    window.setProperty('pendingCrop',
                       {'sx': sx, 'sy': sy, 'sw': sw, 'sh': sh, 'mode': mode})
    _pump(4)


def _select(window, idx):
    window.setProperty('selectedShape', idx)
    window.setProperty('selection', [idx])
    _pump(3)


def _clips(window, idx):
    n = _nodes(window)[idx]
    return tuple(float(n.get(k) or 0) for k in
                 ('clipL', 'clipT', 'clipR', 'clipB'))


def _mode(window, idx):
    return _nodes(window)[idx].get('cropMode')


def _sel_visible(window, name):
    b = _find_by_name(window, name)
    return b is not None and b.isVisible()


# ------------------------------------------------------------------ items 1+2
def test_out_apply_records_and_keeps_outside_pixels(win, qml_warnings):
    """Out apply: record = clip fields + cropMode, and the pixel ring proves
    the render keeps OUTSIDE the box (inside falls to background)."""
    # Deterministic snap: press 58 -> 56, release 120 -> 120 (both on grid 8).
    idx, _ = _mk_rect(win, 58, 150, 62, 40)  # node box ~[56..120]x[152..188]
    _select(win, idx)
    _fill_blue(win, idx)

    # Marquee: full-height band, right edge at canvas-local x=90.
    _crop_drag(win, (0, 140), (90, 200))
    box = _pending(win)
    assert box, 'crop gesture must set pendingCrop'
    assert box.get('mode') == 'In', \
        f'default per gesture must be In (D3), got {box.get("mode")!r}'

    bar = _bar(win)
    assert bar is not None, 'bar must be up with pendingCrop'
    btn = _find_by_name(win, 'cropBarApply', bar)
    assert btn is not None and btn.property('enabled') is True, \
        'box intersects the node -> composable -> Apply enabled (D1)'

    # Toggle to Out through the selector, then apply from the bar.
    out_btn = _find_by_name(win, 'cropModeOut', bar)
    assert out_btn is not None, 'Out selector button missing (ships working)'
    _click_item(win, out_btn)
    _pump(3)
    assert _pending(win)['mode'] == 'Out', 'selector toggle must flip mode'
    _click_item(win, btn)
    _pump(6)
    assert _pending(win) is None, 'Apply must clear pendingCrop'

    n = _nodes(win)[idx]
    # item 2 — record asserts: clip fields from the box, mode tag written.
    assert n.get('cropMode') == 'Out', 'Out apply must write cropMode'
    exp_l = max(0.0, (box['sx'] - n['sx']) / n['sw'])
    exp_t = max(0.0, (box['sy'] - n['sy']) / n['sh'])
    exp_r = max(0.0, (n['sx'] + n['sw'] - (box['sx'] + box['sw'])) / n['sw'])
    exp_b = max(0.0, (n['sy'] + n['sh'] - (box['sy'] + box['sh'])) / n['sh'])
    for key, exp in (('clipL', exp_l), ('clipT', exp_t),
                     ('clipR', exp_r), ('clipB', exp_b)):
        assert abs(float(n.get(key) or 0) - exp) < 1e-6, \
            f'{key}: recorded {n.get(key)} != expected {exp}'
    assert exp_r > 0, 'the box must cut a right strip to prove the ring'
    assert exp_l == 0 and exp_t == 0 and exp_b == 0, \
        'box covers left/top/bottom -> only the right side is cut'

    # item 1 — pixel probe: kept sliver (outside box) stays blue, the
    # inside-box region falls to background.
    img = win.grabWindow()
    kept = _blue_in(img, *P(96, 160), *P(116, 180))
    gone = _blue_in(img, *P(64, 160), *P(86, 180))
    assert kept > 50, f'outside-the-box sliver must stay blue, got {kept}px'
    assert gone < 10, f'inside-the-box region must be background, got {gone}px'
    assert not qml_warnings.messages, qml_warnings.messages


# -------------------------------------------------------------------- item 3
def test_out_guards_rotated_text_and_composition(win, qml_warnings):
    """The Out/In guards: rotated + kind skip, Out only on crop-fresh nodes,
    In skips Out nodes (composition is In∘In only)."""
    # (a) rotated node skips Out
    idx, _ = _mk_rect(win, 58, 40, 62, 40)
    _change(win, idx, 'angle', 45)
    _select(win, idx)
    _set_pending_mode(win, 0.0, 0.0, 0.5, 1.0, 'Out')
    _apply_direct(win)
    assert _mode(win, idx) != 'Out', 'rotated node must skip Out'
    assert _clips(win, idx) == (0.0, 0.0, 0.0, 0.0), \
        'rotated node must not gain clips'

    # (b) Text node skips Out (kind guard)
    idx2, _ = _mk_rect(win, 300, 40, 62, 40)
    _change(win, idx2, 'kind', 'Text')
    _select(win, idx2)
    _set_pending_mode(win, 0.0, 0.0, 0.5, 1.0, 'Out')
    _apply_direct(win)
    assert _mode(win, idx2) != 'Out', 'Text node must skip Out'
    assert _clips(win, idx2) == (0.0, 0.0, 0.0, 0.0), \
        'Text node must not gain clips'

    # (c) Out-on-clipped skip: clip first (In), then Out must not touch it
    idx3, _ = _mk_rect(win, 58, 240, 62, 40)
    _select(win, idx3)
    _set_pending_mode(win, 0.0, 0.0, 90 / 606, 1.0, 'In')
    _apply_direct(win)
    before = _clips(win, idx3)
    assert before[2] > 0, 'In leg must clip the right side first'
    assert _mode(win, idx3) in (None, '', 'In')
    _set_pending_mode(win, 0.0, 0.0, 0.5, 1.0, 'Out')
    _apply_direct(win)
    assert _clips(win, idx3) == before, \
        'Out-on-clipped must skip (clips unchanged)'
    assert _mode(win, idx3) != 'Out', \
        'Out-on-clipped must not write cropMode'

    # (d) In-on-Out skip: an Out node ignores an In gesture
    idx4, _ = _mk_rect(win, 58, 320, 62, 40)
    _select(win, idx4)
    _set_pending_mode(win, 0.0, 0.0, 90 / 606, 1.0, 'Out')
    _apply_direct(win)
    assert _mode(win, idx4) == 'Out', 'fresh node accepts Out'
    out_clips = _clips(win, idx4)
    assert out_clips[2] > 0
    _set_pending_mode(win, 0.0, 0.0, 0.5, 1.0, 'In')
    _apply_direct(win)
    assert _mode(win, idx4) == 'Out', 'In-on-Out must skip (mode unchanged)'
    assert _clips(win, idx4) == out_clips, \
        'In-on-Out must not rewrite the clips'
    assert not qml_warnings.messages, qml_warnings.messages


# -------------------------------------------------------------------- item 4
def test_fresh_session_nodes_include_crop_mode(win, tmp_path):
    """R2: the cropMode role exists from the first append — fresh spawn fills
    "In" (tools.js defaults), and the real load path (openProjectDoc ->
    restore -> Tools.copy) fills a missing key while preserving "Out"."""
    idx, _ = _mk_rect(win, 400, 300, 50, 40)
    n = _nodes(win)[idx]
    assert n.get('cropMode') == 'In', \
        'fresh-session nodes() must include cropMode (tools.js fill)'

    # load path: open a saved project — the keyless node gains "In" (the
    # save stripped it: absent == In), the Out node keeps its tag.
    from design_editor import project_io
    from tests.test_project_io import _project
    doc = _project(tmp_path)
    doc['pages'][0]['nodes'] = [
        {'uid': 'node-9001', 'kind': 'Rectangle',
         'sx': 0.1, 'sy': 0.1, 'sw': 0.2, 'sh': 0.1},
        {'uid': 'node-9002', 'kind': 'Rectangle',
         'sx': 0.4, 'sy': 0.4, 'sw': 0.2, 'sh': 0.1,
         'cropMode': 'Out',
         'clipL': 0.0, 'clipT': 0.0, 'clipR': 0.2, 'clipB': 0.0}]
    path = tmp_path / 'load.json'
    project_io.save_project(doc, path)
    text = path.read_text(encoding='utf-8')

    # the backend wraps the saved doc as {"doc": ...} before handing it over
    ret = QMetaObject.invokeMethod(win, 'openProjectDoc',
                                   Q_RETURN_ARG('QVariant'),
                                   Q_ARG('QVariant',
                                         json.dumps({'doc': json.loads(text)})),
                                   Q_ARG('QVariant', ''))
    msg = ret.toVariant() if hasattr(ret, 'toVariant') else ret
    assert str(msg).startswith('Project opened'), f'open failed: {msg}'
    _pump(8)
    ns = _nodes(win)
    assert len(ns) == 2, 'open must restore the two-node scene'
    assert ns[0].get('cropMode') == 'In', \
        'load path must fill cropMode for a keyless node'
    assert ns[1].get('cropMode') == 'Out', \
        'load path must preserve cropMode "Out"'


# -------------------------------------------------------------------- item 5
def test_round_trip_out_survives_and_save_is_idempotent(tmp_path):
    """Out rides the disk form; In stays off disk (absent == "In"); a save ->
    load -> save cycle is byte-identical (the canonical-doc fixture leg —
    the repo's tests/fixtures files are list-shaped, not project envelopes)."""
    from design_editor import project_io
    from tests.test_project_io import _project

    doc = _project(tmp_path)
    node = {'uid': 'n1', 'kind': 'Rectangle', 'sx': 0.1, 'sy': 0.1,
            'sw': 0.3, 'sh': 0.2, 'cropMode': 'Out',
            'clipL': 0.1, 'clipT': 0.0, 'clipR': 0.25, 'clipB': 0.0}
    doc['pages'][0]['nodes'] = [node]

    path = tmp_path / 'out.json'
    project_io.save_project(doc, path)
    raw = path.read_text(encoding='utf-8')
    assert '"cropMode": "Out"' in raw, 'Out must survive the save'

    loaded, warnings = project_io.load_project(path)
    assert warnings == []
    n = loaded['pages'][0]['nodes'][0]
    assert n['cropMode'] == 'Out' and abs(n['clipR'] - 0.25) < 1e-9, \
        'Out + clips must round-trip'

    # idempotent bytes with an Out node in the mix
    first = path.read_text(encoding='utf-8')
    project_io.save_project(loaded, path)
    assert path.read_text(encoding='utf-8') == first, \
        'save(load(x)) must be byte-stable with Out nodes'

    # In stays off disk: a keyless node saves without cropMode, loads with "In"
    doc2 = _project(tmp_path)
    doc2['pages'][0]['nodes'] = [{'uid': 'n1', 'kind': 'Text',
                                  'sx': 0.0, 'sy': 0.0, 'sw': 0.5, 'sh': 0.2}]
    path2 = tmp_path / 'in.json'
    project_io.save_project(doc2, path2)
    assert '"cropMode"' not in path2.read_text(encoding='utf-8'), \
        'In must stay off disk (absent == In)'
    loaded2, _ = project_io.load_project(path2)
    assert loaded2['pages'][0]['nodes'][0].get('cropMode') == 'In', \
        'load fill must expose cropMode "In"'


# -------------------------------------------------------------------- item 6
def test_export_parity_out_polygon_in_inset():
    """emit Out -> polygon(evenodd, ...) with the four inner coords; In keeps
    the byte-identical inset branch (the render goldens stay untouched)."""
    from design_editor import export_design

    out_node = {'uid': 'n1', 'kind': 'Rectangle', 'sx': 0.1, 'sy': 0.1,
                'sw': 0.4, 'sh': 0.3, 'cropMode': 'Out',
                'clipL': 0.25, 'clipT': 0.1, 'clipR': 0.0, 'clipB': 0.0}
    in_node = {'uid': 'n2', 'kind': 'Rectangle', 'sx': 0.5, 'sy': 0.5,
               'sw': 0.3, 'sh': 0.3, 'cropMode': 'In',
               'clipL': 0.25, 'clipT': 0.1, 'clipR': 0.0, 'clipB': 0.0}
    page = {'id': 'p1', 'name': 'P', 'width': 600, 'height': 400,
            'nodes': [out_node, in_node]}
    design = {'mobile': False, 'height': 400,
              'stack': 'HTML + CSS + JavaScript', 'placement': 'canvas',
              'items': page['nodes'], 'assets': [], 'pages': [page]}
    html = export_design.page_document('T8c', design, page)

    # Out: outer box + inner hole in the task's exact coordinate order
    assert 'clip-path:polygon(evenodd, 0 0, 100% 0, 100% 100%, 0 100%, ' \
        '25.00000% 10.00000%, 0.00000% 10.00000%, ' \
        '0.00000% 0.00000%, 25.00000% 0.00000%)' in html, \
        'Out must emit the evenodd ring with the four inner coords'
    # In: unchanged inset branch (byte-identical to pre-38c output)
    assert 'clip-path:inset(10.00000% 0.00000% 0.00000% 25.00000%)' in html, \
        'In must keep the byte-identical inset branch'


# -------------------------------------------------------------------- item 8
def test_selector_lifecycle(win, qml_warnings):
    """Selector visible iff the bar is up; toggle flips mode + active state;
    the four exit ramps leave no residue; every gesture defaults to In (D3)."""
    idx, _ = _mk_rect(win, 58, 300, 62, 40)
    _select(win, idx)

    # gesture 1: default In, selector rides with the bar
    _crop_drag(win, (0, 290), (90, 350))
    box = _pending(win)
    assert box and box.get('mode') == 'In', 'gesture 1 must default to In'
    bar = _bar(win)
    assert bar is not None
    in_btn = _find_by_name(win, 'cropModeIn', bar)
    out_btn = _find_by_name(win, 'cropModeOut', bar)
    assert in_btn is not None and out_btn is not None, \
        'selector ships inside the bar'
    assert in_btn.property('active') is True and \
        out_btn.property('active') is False, 'In active by default'

    # toggle Out -> active styling flips with the mode
    _click_item(win, out_btn)
    _pump(3)
    assert _pending(win)['mode'] == 'Out'
    assert out_btn.property('active') is True and \
        in_btn.property('active') is False, 'Out active after toggle'
    _click_item(win, in_btn)
    _pump(3)
    assert _pending(win)['mode'] == 'In', 'toggle back to In'

    # exit ramp 1: bar Apply (composable box) clears everything
    apply_btn = _find_by_name(win, 'cropBarApply', bar)
    assert apply_btn is not None and apply_btn.property('enabled') is True
    _click_item(win, apply_btn)
    _pump(6)
    assert _pending(win) is None and _bar(win) is None, \
        'Apply must clear pendingCrop and the bar'
    assert not _sel_visible(win, 'cropModeIn'), \
        'selector must be gone with the bar'

    # exit ramp 2: Escape
    _set_pending(win, 0.3, 0.4, 0.2, 0.2)
    assert _bar(win) is not None and _sel_visible(win, 'cropModeOut')
    win.setProperty('tool', 'Crop')
    _pump(3)
    _key(win, Qt.Key_Escape)
    assert _pending(win) is None, 'Escape must clear pendingCrop'
    assert _bar(win) is None and not _sel_visible(win, 'cropModeOut')

    # exit ramp 3: tool switch
    _set_pending(win, 0.3, 0.4, 0.2, 0.2)
    win.setProperty('tool', 'Select')
    _pump(4)
    assert _pending(win) is None and _bar(win) is None, \
        'tool switch must clear pendingCrop'
    assert not _sel_visible(win, 'cropModeIn')

    # exit ramp 4: bar Cancel
    win.setProperty('tool', 'Crop')
    _pump(3)
    _set_pending(win, 0.3, 0.4, 0.2, 0.2)
    bar = _bar(win)
    cancel = _find_by_name(win, 'cropBarCancel', bar)
    assert cancel is not None
    _click_item(win, cancel)
    _pump(6)
    assert _pending(win) is None and _bar(win) is None, \
        'Cancel must clear pendingCrop'
    assert not _sel_visible(win, 'cropModeIn')

    # D3: a fresh gesture after all that defaults back to In
    _crop_drag(win, (0, 290), (90, 350))
    box = _pending(win)
    assert box and box.get('mode') == 'In', \
        'every new gesture must default to In (D3)'
    assert not qml_warnings.messages, qml_warnings.messages


# ----------------------------------------------------------------------- D1
def test_d1_non_composable_disables_all_apply_paths(win, qml_warnings):
    """Non-composable target: bar Apply, property Apply and Return are all
    disabled, and the status hint posts (no silent no-ops)."""
    # an already-Out node under an Out gesture is not composable
    idx, _ = _mk_rect(win, 58, 60, 62, 40)
    _select(win, idx)
    _set_pending_mode(win, 0.0, 0.0, 90 / 606, 1.0, 'Out')
    _apply_direct(win)
    assert _mode(win, idx) == 'Out'

    # onToolChanged nulls pendingCrop unconditionally -> switch tools FIRST
    win.setProperty('tool', 'Crop')  # _mk_rect switched tools; Return needs Crop
    _pump(3)
    _set_pending_mode(win, 0.0, 0.0, 90 / 606, 1.0, 'Out')
    _pump(3)
    assert 'no selected object can be cropped' in str(win.property('exportMessage')), \
        'non-composable bar must post the one-line status hint (D1)'

    bar = _bar(win)
    assert bar is not None, 'bar stays up so the disabled state is visible'
    apply_btn = _find_by_name(win, 'cropBarApply', bar)
    assert apply_btn is not None and apply_btn.property('enabled') is False, \
        'bar Apply must be disabled when nothing would crop'
    prop_btn = _apply_button(win)
    assert prop_btn is not None and prop_btn.property('enabled') is False, \
        'property Apply must be disabled when nothing would crop'
    ret = _return_shortcut(win)
    assert ret is not None and ret.property('enabled') is False, \
        'Return must be disabled when nothing would crop'

    # cancel out so later tests start clean
    win.setProperty('pendingCrop', None)
    _pump(3)
    assert not qml_warnings.messages, qml_warnings.messages


def test_d1_partial_selection_crops_eligible_subset(win, qml_warnings):
    """Partial compositability: with one eligible + one ineligible node the
    paths enable, and only the eligible subset takes the crop."""
    # node A: already Out (ineligible under an Out gesture)
    idx_a, _ = _mk_rect(win, 58, 130, 62, 40)
    _select(win, idx_a)
    _set_pending_mode(win, 0.0, 0.0, 90 / 606, 1.0, 'Out')
    _apply_direct(win)
    assert _mode(win, idx_a) == 'Out'
    a_clips = _clips(win, idx_a)

    # node B: crop-fresh (eligible)
    idx_b, _ = _mk_rect(win, 300, 130, 62, 40)

    # both selected under an Out gesture -> enabled (B would crop).
    # Box right edge at local x=340: covers A (56..120), cuts B (~300..368).
    win.setProperty('selection', [idx_a, idx_b])
    win.setProperty('selectedShape', idx_b)
    win.setProperty('tool', 'Crop')  # _mk_rect switched tools; Return needs Crop
    _pump(3)
    _set_pending_mode(win, 0.0, 0.0, 340 / 606, 1.0, 'Out')
    _pump(3)
    bar = _bar(win)
    apply_btn = _find_by_name(win, 'cropBarApply', bar)
    assert apply_btn is not None and apply_btn.property('enabled') is True, \
        'a partially-composable selection must enable Apply (D1)'
    prop_btn = _apply_button(win)
    assert prop_btn is not None and prop_btn.property('enabled') is True
    ret = _return_shortcut(win)
    assert ret is not None and ret.property('enabled') is True

    _click_item(win, apply_btn)
    _pump(6)
    assert _pending(win) is None
    n_a, n_b = _nodes(win)[idx_a], _nodes(win)[idx_b]
    assert n_a.get('cropMode') == 'Out' and \
        tuple(float(n_a.get(k) or 0) for k in
              ('clipL', 'clipT', 'clipR', 'clipB')) == a_clips, \
        'the ineligible node must stay untouched'
    assert n_b.get('cropMode') == 'Out', \
        'the eligible node must take the Out crop'
    assert float(n_b.get('clipR') or 0) > 0, \
        'the eligible node must record the cut'
    assert not qml_warnings.messages, qml_warnings.messages
