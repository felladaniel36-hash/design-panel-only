"""Step 33 (B2 fix): alpha-0-fill guide Rectangles -> stroke-only Shapes.

Diagnosis (settled by the user's GPU tests + Step-32 probe): the black
painter is the corner-edit guide Rectangle (``color:"transparent"`` +
``border``) at Panel.qml guide sites — QQuickRectangle alpha-0 fills
render opaque black on the user's GPU in device-size windows; ShapePath
alpha-0 fills (State A, the dashed outline) render clean.

Fix: all four guide sites from the Step-32 symmetry sweep are now
stroke-only ``VS.Shape`` + ``VS.ShapePath`` (``fillColor:"transparent"``
— the proven-safe primitive) with a sharp-rect ``PathSvg`` path:

  * corner edit guide  — ``#303030``/``#aab5c6`` (showPaper), 1/zoom
  * Design Section     — ``#a68cff``, 1/zoom
  * text overflow      — ``#dc2626``, 1/zoom
  * text-edit halo     — ``#168aff``, 1/zoom, margins -2/zoom, z:-1

Coverage: source pins (zero ``color:"transparent"``+border Rectangle
pairs; byte-identical corner gate binding; per-site stroke snippets);
behavioral gate matrix for the corner guide (present iff Shape +
selected + Rectangle + corner>0; controls corner=0 / Ellipse /
deselected / Pick); value pins (stroke/fill/device-width/path) for all
four guides at z1/z6/z15; no QML warnings.

The fifth transparent+border Rectangle (``wireframeOutline``,
``color: "transparent"`` with a space, unscaled ``border.width:1``,
invisible in the black state per Step-32) was outside Step 33's
four-site scope; Step 34 converted it too, completing the guide class
— same stroke-only pattern with ``strokeWidth:1`` kept unscaled
(byte-equivalent; the /zoom question is separate), gated by
``panel.wireframeMode``. Step 35 converted the last alpha-0 instance
anywhere (``previewLayer``, the flow-preview delegate: Rectangle →
Item, ``color: "transparent"`` dropped) and the pin is now an
absolute class ban: a sweep over ALL ``design_editor/*.qml`` asserts
zero ``color`` + ``"transparent"`` (any spacing) and zero alpha-0
literals (``#00000000``, ``rgba(0,0,0,0)``) assigned to item color
properties — ShapePath ``fillColor:"transparent"`` (the proven-safe
B2 primitive) and GradientStop fallbacks stay allowed.

Run with ``QT_QPA_PLATFORM=offscreen pytest`` (set here too).
"""
import os
import re
from pathlib import Path

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
pytest.importorskip('PySide6')

from PySide6.QtCore import (Q_ARG, QEvent, QMetaObject, Q_RETURN_ARG,  # noqa: E402
                            QPointF, QCoreApplication, Qt)
from PySide6.QtGui import QColor, QMouseEvent  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PANEL_QML = ROOT / 'design_editor' / 'Panel.qml'
PANEL = PANEL_QML.read_text()

GATE_CORNER = ('!!obj.nodeOverlay && !obj.overlayClipped && obj.node.corner>0 && '
               'Vector.canRoundRectangle(obj.style,obj.node.sw*panel.gridSpec.w,'
               'obj.node.sh*panel.gridSpec.h)')


# ------------------------------------------------------------------ source pins

def test_no_alpha0_fill_border_rect_pairs():
    """Spec grep: zero Rectangle{...color:"transparent"...border} pairs."""
    pat = re.compile(r'Rectangle\s*\{[^}]*color:"transparent"[^}]*border\.',
                     re.S)
    m = pat.search(PANEL)
    assert m is None, (
        'alpha-0-fill Rectangle+border pair remains at line '
        f'{PANEL[:m.start()].count(chr(10)) + 1}')


def test_corner_gate_binding_byte_identical():
    """The corner guide's visible binding must not change with the fix."""
    assert GATE_CORNER in PANEL, 'corner gate binding altered by Step 33'


def test_four_sites_are_stroke_only_shapes():
    """Each converted site: VS.Shape + VS.ShapePath stroke + rect PathSvg."""
    sites = {
        'corner': ('id:cornerGuide', 'panel.showPaper?"#303030":"#aab5c6"'),
        'section': ('id:sectionGuide', 'strokeColor:"#a68cff"'),
        'overflow': ('id:overflowGuide', 'strokeColor:"#dc2626"'),
        'halo': ('id:haloGuide', 'strokeColor:"#168aff"'),
    }
    for name, (marker, stroke) in sites.items():
        assert marker in PANEL, f'{name} guide marker missing'
        assert stroke in PANEL, f'{name} guide stroke missing'
    assert PANEL.count('strokeWidth:1/panel.zoom') >= 4, \
        'a guide lost its 1/zoom device-constant width'
    assert PANEL.count('PathSvg { path:"M0 0H"') == 4, \
        'sharp-rect path template count wrong'
    # the old corner-guide Rectangle lines are gone
    assert 'border.color:panel.showPaper?"#303030":"#aab5c6"' not in PANEL
    assert 'border.color:"#a68cff"' not in PANEL
    assert 'border.color:"#dc2626"' not in PANEL
    assert 'Rectangle {anchors.fill:parent;anchors.margins:-2/panel.zoom' \
        not in PANEL


def test_no_alpha0_item_colors_anywhere():
    """Step 35 absolute class ban: zero alpha-0 item fills, all QML files.

    Catches any spacing of ``color`` + ``"transparent"`` plus the
    alpha-0 literals ``#00000000`` / ``rgba(0,0,0,0)`` assigned to a
    color property. ShapePath ``fillColor:"transparent"`` (the
    proven-safe B2 primitive, capital C) and GradientStop/JS-fallback
    literals are not item color assignments and stay allowed.
    """
    pats = (
        (re.compile(r'color\s*:\s*"transparent"'), 'color+"transparent"'),
        (re.compile(r'color\s*:\s*"#00000000"'), 'color+#00000000'),
        (re.compile(r'color\s*:\s*rgba\(\s*0\s*,\s*0\s*,\s*0\s*,\s*0\s*\)'),
         'color+rgba(0,0,0,0)'),
    )
    offenders = []
    for f in sorted((ROOT / 'design_editor').glob('*.qml')):
        text = f.read_text()
        for pat, label in pats:
            for m in pat.finditer(text):
                line = text[:m.start()].count('\n') + 1
                offenders.append(f'{f.name}:{line} {label}')
    assert not offenders, 'alpha-0 item color(s): ' + '; '.join(offenders)


# --------------------------------------------------------------- behavioral

def _pump(n=15):
    for _ in range(n):
        QCoreApplication.processEvents()


def _send(window, etype, pos, b, bs):
    QCoreApplication.sendEvent(window, QMouseEvent(
        etype, QPointF(pos), QPointF(pos), b, bs, Qt.NoModifier))


def _nodes(window):
    r = QMetaObject.invokeMethod(window, 'nodes', Q_RETURN_ARG('QVariant'))
    return list((r.toVariant() if hasattr(r, 'toVariant') else r) or [])


def _change(window, idx, key, value):
    QMetaObject.invokeMethod(window, 'change', Q_ARG('QVariant', idx),
                             Q_ARG('QVariant', key), Q_ARG('QVariant', value))
    _pump(4)


def _spawn(window, tool, x, y, dx=110, dy=60):
    n0 = len(_nodes(window))
    window.setProperty('tool', tool)
    _pump(4)
    c = QPointF(x, y)
    _send(window, QEvent.Type.MouseButtonPress, c, Qt.LeftButton, Qt.LeftButton)
    _pump(3)
    for k in range(1, 7):
        _send(window, QEvent.Type.MouseMove,
              QPointF(c.x() + dx * k / 6, c.y() + dy * k / 6),
              Qt.NoButton, Qt.LeftButton)
        _pump(2)
    _send(window, QEvent.Type.MouseButtonRelease,
          QPointF(c.x() + dx, c.y() + dy), Qt.LeftButton, Qt.NoButton)
    _pump(6)
    return len(_nodes(window)) - n0


def _walk(item):
    out, stack = [], [item]
    while stack:
        cur = stack.pop()
        out.append(cur)
        for c in getattr(cur, 'childItems', lambda: [])():
            stack.append(c)
    return out


def _vsi_for(window, idx):
    ns = _nodes(window)
    if idx < 0 or idx >= len(ns):
        return None
    n = ns[idx]
    for o in _walk(window.contentItem()):
        try:
            if 'VectorShapeItem' not in o.metaObject().className():
                continue
            sd = o.property('styleData')
            sd = sd.toVariant() if hasattr(sd, 'toVariant') else sd
            if isinstance(sd, dict) and \
                    abs(sd.get('sx', -9) - n['sx']) < 1e-6 and \
                    abs(sd.get('sy', -9) - n['sy']) < 1e-6:
                return o
        except RuntimeError:
            continue
    return None


def _set_zoom(window, z, target_idx):
    cur = window.property('zoom')
    cur = cur.toVariant() if hasattr(cur, 'toVariant') else cur
    cur = float(cur or 1.0)
    v = _vsi_for(window, target_idx)
    if v is None:
        # text nodes have no VectorShapeItem — plain zoom is enough for pins
        window.setProperty('zoom', z)
        _pump(6)
        return
    vp = v
    while vp.parentItem() is not None and \
            vp.parentItem() is not window.contentItem():
        vp = vp.parentItem()
    p = v.mapToScene(QPointF(v.width() / 2, v.height() / 2))
    q = vp.mapFromScene(p)
    x, y = q.x(), q.y()
    if abs(cur - z) < 1e-9:
        c = v.mapToScene(QPointF(v.width() / 2, v.height() / 2))
        img = window.grabWindow()
        wx, wy = img.width() / 2, img.height() / 2
        window.setProperty('panX',
                           float(window.property('panX') or 0) + (wx - c.x()))
        window.setProperty('panY',
                           float(window.property('panY') or 0) + (wy - c.y()))
        _pump(5)
        return
    px = float(window.property('panX') or 0)
    py = float(window.property('panY') or 0)
    window.setProperty('panX', x - (x - px) * z / cur)
    window.setProperty('panY', y - (y - py) * z / cur)
    window.setProperty('zoom', z)
    _pump(6)


def _state(window, tool, sel, z=None, idx=None):
    window.setProperty('tool', tool)
    _pump(4)
    if sel is None:
        window.setProperty('selectedShape', -1)
        window.setProperty('selection', [])
    else:
        window.setProperty('selectedShape', sel)
        window.setProperty('selection', [sel])
    _pump(3)
    if z is not None:
        _set_zoom(window, z, idx)
        _pump(4)


def _find_guides(window, stroke_hex):
    """Visible QQuickShapes whose ShapePath stroke == stroke_hex.

    dashPattern is unreadable (QList<double> converter) and is therefore
    not used; callers discriminate by device width instead (e.g. halo
    1.0/px vs dashed outline 1.25/px).
    """
    hits = []
    for o in _walk(window.contentItem()):
        try:
            if not o.metaObject().className().startswith('QQuickShape'):
                continue
            if not o.isVisible():
                continue
            for ch in o.findChildren(object):
                try:
                    if ch.metaObject().className() != 'QQuickShapePath':
                        continue
                    sc = ch.property('strokeColor')
                    sc = sc.name(QColor.NameFormat.HexArgb) \
                        if isinstance(sc, QColor) else ''
                    if sc != stroke_hex:
                        continue
                    sw = float(ch.property('strokeWidth') or 0)
                    fcv = ch.property('fillColor')
                    fc = fcv.name(QColor.NameFormat.HexArgb) \
                        if isinstance(fcv, QColor) else repr(fcv)
                    path = ''
                    for p in ch.findChildren(object):
                        try:
                            v = p.property('path')
                        except Exception:
                            v = None
                        if isinstance(v, str) and v:
                            path = v
                            break
                    hits.append({'sw': sw, 'fill': fc, 'path': path})
                except RuntimeError:
                    continue
        except RuntimeError:
            continue
    return hits


def _pin(window, label, stroke_hex, z, idx, want_dev_width=1.0):
    _set_zoom(window, z, idx)
    _pump(4)
    hits = [h for h in _find_guides(window, stroke_hex)
            if abs(h['sw'] * z - want_dev_width) < 0.03]
    assert hits, (f'{label}: guide missing @z{z} '
                  f'(stroke {stroke_hex}, device~{want_dev_width})')
    g = hits[0]
    assert g['fill'] == '#00000000', f'{label}: fill not alpha-0: {g["fill"]}'
    dev = g['sw'] * z
    assert abs(dev - want_dev_width) < 0.03, \
        f'{label}: device width {dev:.3f} != {want_dev_width} @z{z}'
    assert g['path'].startswith('M0 0H') and g['path'].endswith('H0Z'), \
        f'{label}: not a sharp-rect path: {g["path"]!r}'


def _pin_unscaled(window, label, stroke_hex, z, idx):
    """Wireframe outline pin: strokeWidth stays 1 item-px (unscaled, NOT /zoom)."""
    _set_zoom(window, z, idx)
    _pump(4)
    hits = [h for h in _find_guides(window, stroke_hex)
            if abs(h['sw'] - 1.0) < 1e-6]
    assert hits, (f'{label}: guide missing @z{z} '
                  f'(stroke {stroke_hex}, sw==1 unscaled)')
    g = hits[0]
    assert g['fill'] == '#00000000', f'{label}: fill not alpha-0: {g["fill"]}'
    assert 'undefined' not in g['path'], \
        f'{label}: path binding broken: {g["path"]!r}'
    assert g['path'].startswith('M0 0H') and g['path'].endswith('H0Z'), \
        f'{label}: not a sharp-rect path: {g["path"]!r}'


@pytest.fixture(scope='module')
def qml_warnings(qapp):
    """Capture QML warning/critical messages (same contract as R4)."""
    from PySide6.QtCore import QtMsgType, qInstallMessageHandler
    captured = []

    def handler(mode, context, message):
        if mode in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg,
                    QtMsgType.QtFatalMsg):
            captured.append(f'{mode}: {message}')

    qInstallMessageHandler(handler)
    try:
        yield captured
    finally:
        qInstallMessageHandler(None)


@pytest.fixture(scope='module')
def win(qapp, qml_warnings):
    from design_editor import create_window
    engine, backend, window = create_window(show_setup=False)
    window.show()
    _pump(25)
    window.setProperty('layoutMode', 'Web')
    _pump(5)
    yield window
    window.hide()
    window.deleteLater()


def test_corner_guide_gate_matrix(win):
    """Present iff Shape + selected + Rectangle + corner>0 (Step-32 gates)."""
    assert _spawn(win, 'Rectangle', 300, 240) == 1, 'rect spawn failed'
    idx = len(_nodes(win)) - 1
    _change(win, idx, 'fill', 'None')
    _change(win, idx, 'stroke', 0)
    _change(win, idx, 'corner', 16)
    n = _nodes(win)[idx]
    assert n.get('kind') == 'Rectangle' and (n.get('corner') or 0) > 0

    # present: Shape + selected + corner16
    _state(win, 'Shape', idx, 6.0, idx)
    assert _find_guides(win, '#ff303030'), \
        'corner guide missing in the black-reference state'

    # control: corner=0 -> absent
    _change(win, idx, 'corner', 0)
    _pump(3)
    assert not _find_guides(win, '#ff303030'), 'corner=0 must be absent'
    _change(win, idx, 'corner', 16)
    _pump(3)

    # control: Ellipse (canRoundRectangle false) with corner16 -> absent
    assert _spawn(win, 'Ellipse', 640, 240) == 1, 'ellipse spawn failed'
    eidx = len(_nodes(win)) - 1
    _change(win, eidx, 'corner', 16)
    _state(win, 'Shape', eidx, 6.0, eidx)
    assert not _find_guides(win, '#ff303030'), \
        'Ellipse must be absent (canRoundRectangle=false)'

    # control: deselected -> absent
    _state(win, 'Shape', idx, 6.0, idx)
    win.setProperty('selectedShape', -1)
    win.setProperty('selection', [])
    _pump(3)
    assert not _find_guides(win, '#ff303030'), 'deselected must be absent'

    # control: Pick tool -> absent
    _state(win, 'Pick', idx, 6.0, idx)
    assert not _find_guides(win, '#ff303030'), 'Pick tool must be absent'

    # restore -> present again
    _state(win, 'Shape', idx, 6.0, idx)
    assert _find_guides(win, '#ff303030'), 're-select must restore'


def test_corner_guide_value_pins(win):
    """stroke/fill/device-width/path at z1/z6/z15 (Step-32 §5 mirror)."""
    rect_idx = next(i for i, n in enumerate(_nodes(win))
                    if n.get('kind') == 'Rectangle' and (n.get('corner') or 0) > 0)
    _state(win, 'Shape', rect_idx, 6.0, rect_idx)
    for z in (1.0, 6.0, 15.0):
        _pin(win, 'corner', '#ff303030', z, rect_idx)


def test_text_halo_and_overflow_value_pins(win):
    """Halo (edit session) and overflow guides at z1/z6/z15."""
    assert _spawn(win, 'Text', 240, 520, 140, 70) == 1, 'text spawn failed'
    tidx = len(_nodes(win)) - 1
    editing = win.property('editingTextUid')
    editing = editing.toVariant() if hasattr(editing, 'toVariant') else editing
    assert editing, 'text edit session missing (halo gate)'

    # halo: stroke #168aff, device-constant 1px (outline1.25 filtered out)
    for z in (1.0, 6.0, 15.0):
        _pin(win, 'halo', '#ff168aff', z, tidx)

    # overflow: paragraph text forced to overflow its box
    # (do NOT finishTextEdit(False) first: cancel deletes the empty node)
    _change(win, tidx, 'caption',
            'Overflow probe line one, line two, line three, '
            'line four, line five, line six.')
    _change(win, tidx, 'sh', 0.02)
    _pump(4)
    n = _nodes(win)[tidx]
    assert (n.get('paragraphText') is True) and \
        float(n.get('sh') or 0) < 0.05, 'overflow fixture not armed'
    for z in (1.0, 6.0, 15.0):
        _pin(win, 'overflow', '#ffdc2626', z, tidx)


def test_section_guide_value_pins(win):
    """Design Section guide at z1/z6/z15 (no UI creator: model kind change)."""
    n_before = len(_nodes(win))
    # caption is non-empty -> finishTextEdit(False) keeps the text node
    QMetaObject.invokeMethod(win, 'finishTextEdit', Q_ARG('QVariant', False))
    _pump(6)
    assert len(_nodes(win)) == n_before, 'text node lost on session close'
    _set_zoom(win, 1.0, 0)
    _pump(4)
    assert _spawn(win, 'Rectangle', 470, 380) == 1, 'rect spawn failed'
    sidx = len(_nodes(win)) - 1
    _change(win, sidx, 'kind', 'Design Section')
    _pump(4)
    assert _nodes(win)[sidx].get('kind') == 'Design Section', \
        'model kind change refused'
    for z in (1.0, 6.0, 15.0):
        _pin(win, 'section', '#ffa68cff', z, sidx)


def test_wireframe_guide_gate_and_value_pins(win):
    """Step 34 fifth site: present iff wireframeMode; strokeWidth unscaled."""
    idx = 0  # rect0 from the gate matrix (has a VSI for recentering)
    win.setProperty('wireframeMode', False)
    _pump(4)
    assert not _find_guides(win, '#ff3b82f6'), \
        'wireframe outline must be absent when wireframeMode is off'
    win.setProperty('wireframeMode', True)
    _pump(6)
    assert _find_guides(win, '#ff3b82f6'), \
        'wireframe outline must be present when wireframeMode is on'
    for z in (1.0, 6.0, 15.0):
        _pin_unscaled(win, 'wireframe', '#ff3b82f6', z, idx)
    win.setProperty('wireframeMode', False)
    _pump(4)
    assert not _find_guides(win, '#ff3b82f6'), \
        'wireframe outline must be absent after toggling off'


def test_preview_layer_is_no_longer_a_rectangle(win):
    """Step 35: responsive-preview delegate is an Item, not a QQuickRectangle."""
    if not _nodes(win):
        assert _spawn(win, 'Rectangle', 300, 240) == 1, 'spawn failed'
    win.setProperty('responsivePreview', True)
    _pump(8)
    try:
        fp = None
        for o in _walk(win.contentItem()):
            try:
                if 'Flickable' in o.metaObject().className() \
                        and o.isVisible() and o.property('ratio') is not None:
                    fp = o
                    break
            except RuntimeError:
                continue
        assert fp is not None, 'flow-preview Flickable not visible'
        # Flickable reparents its QML children into contentItem
        pool = list(fp.childItems())
        content = fp.property('contentItem')
        if content is not None:
            try:
                pool += content.childItems()
            except RuntimeError:
                pass
        cols = [c for c in pool if 'Column' in c.metaObject().className()]
        assert cols, 'flow Column missing'
        # Repeater reparents delegates to the Column: its children ARE
        # the previewLayer items.
        delegates = [d for c in cols for d in c.childItems()]
        assert delegates, 'preview delegates missing'
        for d in delegates:
            cn = d.metaObject().className()
            assert 'QQuickRectangle' not in cn, \
                f'previewLayer still a Rectangle: {cn}'
    finally:
        win.setProperty('responsivePreview', False)
        _pump(4)


def test_no_qml_warnings_during_scenario(win, qml_warnings):
    """The converted guides must not log QML warnings at runtime."""
    assert qml_warnings == [], f'QML warnings: {qml_warnings[:5]}'
