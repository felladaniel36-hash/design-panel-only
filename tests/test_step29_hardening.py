"""Step 29 (B2): fillColor hardening + GeometryRenderer switch + MSAA.

Part A (the data landmine): fill:"Solid" + invalid/empty tint used to
evaluate to an invalid QColor — opaque black (#ff000000) — at
VectorShapeItem.qml:37 (proven by the Step-28 probe matrix); fill:"None"
was always #00000000. The binding now sanitises: valid 3/6/8-hex or
Qt-named colour passes through, anything else -> explicit #00000000,
with a one-shot console.warn when fill==="Solid" and the tint is
unparseable. Symmetry audit: strokeColor/outline (L32) had the same
invalid-QColor class — declared default is black, so the fix pins
invalid -> explicit #000000 (visually unchanged, never an invalid
color), and the Linear/Radial gradient stops (same file) are hardened
with the same helper.

Part B (the renderer experiment): every preferredRendererType:
CurveRenderer is removed repo-wide (VectorShapeItem, ArtboardChrome,
CurvedTextItem, Panel nodeOverlay, VectorGlyph) so QML falls back to
the Qt default GeometryRenderer — the specialised GPU-only shader the
offscreen software path never executed (why B2 was unreproducible
offscreen, while the user's GPU showed black at 224–1500%); and
design_editor/__main__.py installs a default QSurfaceFormat with
samples:4 BEFORE the QApplication is constructed (AA via MSAA).

B2 stays OPEN pending the user's GPU retest: this hardening removes the
invalid-color path, the renderer switch removes the suspect path, but
neither is claimed as the confirmed root cause until the user reports.
"""
import os
import re
from pathlib import Path

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
pytest.importorskip('PySide6')
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import (Q_ARG, QEvent, QMetaObject, Q_RETURN_ARG,  # noqa: E402
                            QPointF, QCoreApplication, Qt)
from PySide6.QtGui import QColor, QMouseEvent  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


def _pump(n=1):
    for _ in range(n):
        QCoreApplication.processEvents()


@pytest.fixture(scope='module')
def win(qapp):
    from design_editor import create_window
    engine, backend, window = create_window(show_setup=False)
    window.show()
    _pump(25)
    window.setProperty('layoutMode', 'Web')
    _pump(5)
    yield window
    window.hide()
    window.deleteLater()
    _pump(3)


def _walk(item):
    out, stack = [], [item]
    while stack:
        cur = stack.pop()
        out.append(cur)
        for child in getattr(cur, 'childItems', lambda: [])():
            stack.append(child)
    return out


def _send(window, etype, pos, button, buttons, modifiers=Qt.NoModifier):
    QCoreApplication.sendEvent(window, QMouseEvent(
        etype, QPointF(pos), QPointF(pos), button, buttons, modifiers))


def _spawn_rect(window, x, y, dx=70, dy=50):
    """R6 press-drag Rectangle spawn (node is last)."""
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


def _nodes(window):
    ret = QMetaObject.invokeMethod(window, 'nodes', Q_RETURN_ARG('QVariant'))
    value = ret.toVariant() if hasattr(ret, 'toVariant') else ret
    return list(value or [])


def _change(window, idx, key, value):
    ret = QMetaObject.invokeMethod(window, 'change',
                                   Q_ARG('QVariant', idx),
                                   Q_ARG('QVariant', key),
                                   Q_ARG('QVariant', value))
    return ret.toVariant() if hasattr(ret, 'toVariant') else ret


def _read_color(window, prop):
    """Read ``prop`` off the spawn's own ShapePath as a VALUE.

    QObject wrappers captured across frames die with the delegate
    rebuild (shiboken "already deleted"), so the value is read inside
    the same frame that found the object and only the QColor is
    returned. Retries with a short pump until a readable path appears.
    Returns (valid, '#aarrggbb') or None."""
    for _ in range(10):
        _pump(2)
        vsi = next((o for o in _walk(window.contentItem())
                    if 'VectorShapeItem' in o.metaObject().className()), None)
        if vsi is None:
            continue
        for obj in vsi.findChildren(object):
            try:
                if obj.metaObject().className() == 'QQuickShapePath':
                    c = obj.property(prop)  # in-frame read, return value
                    if isinstance(c, QColor):
                        return (c.isValid(), _hex(c))
                    return (False, str(c))
            except RuntimeError:
                continue
    return None


def _fill_hex(window):
    """Fresh fillColor read -> (valid, '#aarrggbb')."""
    got = _read_color(window, 'fillColor')
    assert got is not None, 'no readable own ShapePath'
    return got


def _gradient_tint_hex(window):
    """Position-0 GradientStop color (the tint stop) -> (valid, hex) or None.

    Values are read in-frame (wrapper-lifetime rule above)."""
    for _ in range(10):
        _pump(2)
        vsi = next((o for o in _walk(window.contentItem())
                    if 'VectorShapeItem' in o.metaObject().className()), None)
        if vsi is None:
            continue
        found = False
        tint = None
        for obj in vsi.findChildren(object):
            try:
                if 'GradientStop' not in obj.metaObject().className():
                    continue
                found = True
                if abs(float(obj.property('position')) - 0.0) < 1e-6:
                    c = obj.property('color')
                    tint = (c.isValid(), _hex(c)) if isinstance(c, QColor) \
                        else (False, str(c))
            except RuntimeError:
                tint = None
                found = False
                break
        if found and tint is not None:
            return tint
    return None


def _hex(c):
    return c.name(QColor.NameFormat.HexArgb) if isinstance(c, QColor) else str(c)


# ---------------------------------------------------------------- Part A

def test_fill_solid_invalid_tint_is_transparent_not_black(win):
    """fill:"Solid" + unparseable/empty tint -> explicit #00000000 (valid),
    never the pre-fix invalid-QColor black #ff000000 (Step-28 pin)."""
    _spawn_rect(win, 150, 450)
    idx = len(_nodes(win)) - 1
    assert _read_color(win, 'fillColor') is not None, 'no own ShapePath after spawn'
    # invalid / empty tints: transparent, valid, and never black
    for tint in ('', 'not-a-color', '#12345'):
        _change(win, idx, 'fill', 'Solid')
        _change(win, idx, 'tint', tint)
        _pump(3)
        valid, hexv = _fill_hex(win)
        assert valid, \
            f'tint={tint!r}: fillColor is an invalid QColor (pre-fix black landmine)'
        assert hexv == '#00000000', f'tint={tint!r}: {hexv} != #00000000'
    # valid tints pass through untouched
    for tint, want in (('#3355ff', '#ff3355ff'), ('red', '#ffff0000')):
        _change(win, idx, 'tint', tint)
        _pump(3)
        valid, hexv = _fill_hex(win)
        assert valid
        assert hexv == want, f'tint={tint!r}: {hexv} != {want}'


def test_fill_none_stays_transparent_at_all_zooms(win):
    """fill:"None" -> #00000000 at every zoom (Step-28 measurement path)."""
    _spawn_rect(win, 400, 450)
    idx = len(_nodes(win)) - 1
    _change(win, idx, 'fill', 'None')
    _change(win, idx, 'tint', '#3355ff')
    _pump(3)
    for zoom in (1.0, 2.0, 6.0, 20.0):
        win.setProperty('zoom', zoom)
        _pump(3)
        valid, hexv = _fill_hex(win)
        assert valid
        assert hexv == '#00000000', f'zoom={zoom}: {hexv} != #00000000'
    win.setProperty('zoom', 1.0)
    _pump(2)


def test_outline_invalid_never_yields_invalid_color(win):
    """Symmetry audit (spec): outline is the SAME invalid-QColor class.
    Declared default is black (#000000), so invalid input must land on
    explicit valid #ff000000 — never an invalid QColor (pre-fix)."""
    _spawn_rect(win, 650, 450)
    idx = len(_nodes(win)) - 1
    _change(win, idx, 'stroke', 1.0)  # stroke>0 so strokeColor is painted
    _change(win, idx, 'outline', 'not-a-color')
    _pump(3)
    got = _read_color(win, 'strokeColor')
    assert got is not None, 'no readable own ShapePath'
    valid, hexv = got
    assert valid, \
        'outline invalid -> strokeColor is an invalid QColor (same class as L37)'
    assert hexv == '#ff000000', f'{hexv} != #ff000000 (declared black)'
    _change(win, idx, 'outline', '#3355ff')
    _pump(3)
    got = _read_color(win, 'strokeColor')
    assert got is not None and got[1] == '#ff3355ff', got


def test_gradient_tint_invalid_hardened(win):
    """Linear/Radial GradientStops share styleData.tint — same landmine,
    same helper: stop0 with unparseable tint must be valid #00000000."""
    _spawn_rect(win, 250, 600)
    idx = len(_nodes(win)) - 1
    _change(win, idx, 'fill', 'Linear')
    _change(win, idx, 'tint', 'junk!')
    _pump(3)
    got = _gradient_tint_hex(win)
    assert got is not None, 'no readable position-0 GradientStop'
    valid, hexv = got
    assert valid, 'gradient stop0 tint invalid (pre-fix black)'
    assert hexv == '#00000000', f'{hexv} != #00000000'


# ---------------------------------------------------------------- Part B

def test_no_curve_renderer_left_in_qml():
    """Every Shape must fall back to the Qt default GeometryRenderer
    (empirically preferredRendererType=0 when the line is absent)."""
    offenders = []
    for qml in sorted((REPO / 'design_editor').glob('*.qml')):
        text = qml.read_text()
        if 'CurveRenderer' in text or 'preferredRendererType' in text:
            offenders.append(qml.name)
    assert not offenders, f'CurveRenderer/preferredRendererType still in {offenders}'


def test_fillcolor_source_pins():
    """Source pins: explicit #00000000 (no `transparent` keyword), the
    sanitizer + one-shot warn guard present, strokeColor hardened too."""
    text = (REPO / 'design_editor' / 'VectorShapeItem.qml').read_text()
    # old ternary `? root.styleData.tint : "transparent"` must be gone
    assert 'root.styleData.tint : "transparent"' not in text, \
        'pre-fix fillColor ternary still present'
    assert text.count('#00000000') >= 3, 'explicit transparent missing'
    assert '_normColor' in text, 'sanitizer helper missing'
    assert 'strokeColor: root._normColor(root.styleData.outline)' in text, \
        'strokeColor not hardened'
    # one-shot warn when fill==="Solid" + unparseable tint
    assert 'console.warn' in text, 'one-shot warn missing'
    assert re.search(r'_warned\w*\s*=\s*true', text), 'one-shot guard missing'


def test_msaa_format_before_app_construction():
    """design_editor/__main__.py (what start.sh launches): default
    QSurfaceFormat with samples:4 installed BEFORE QApplication is
    constructed; boot smoke (start.sh 124) covers the wiring."""
    src = (REPO / 'design_editor' / '__main__.py').read_text()
    assert 'QSurfaceFormat' in src, 'no QSurfaceFormat in __main__.py'
    assert re.search(r'setSamples\(\s*4\s*\)', src), 'samples:4 missing'
    fmt_at = src.index('setDefaultFormat')
    app_at = src.index('QApplication(')
    assert fmt_at < app_at, \
        'setDefaultFormat must run before QApplication construction'
