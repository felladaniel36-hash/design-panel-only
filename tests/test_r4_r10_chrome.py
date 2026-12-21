"""Step 21 (R4 + R10): chrome/outline/handle parity and paint stability.

R4: the shape's fill/stroke render properties must be identical at zoom 1
and zoomed with the Shape tool active, and the blue fill must actually be
painted at both zooms (the QA "black flood" would zero the blue pixel
count). Repeated zooming must not flip the values.

R10: after a crop, the grips, the selection outline and the crop frame
must all sit on the crop rectangle — the same rect the paint clipper
(VectorShapeItem.leftClip/topClip/rightClip/bottomClip) uses. Pre-fix the
chrome read the pre-crop textInkBounds (full box) and failed.

Run with ``QT_QPA_PLATFORM=offscreen pytest`` (set here too).
"""

from PySide6.QtCore import Q_ARG, QPointF, QMetaObject
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import math

import pytest

pytest.importorskip('PySide6')

from PySide6.QtCore import QtMsgType, qInstallMessageHandler  # noqa: E402


class _Warnings:
    def __init__(self):
        self.messages = []


@pytest.fixture()
def qml_warnings(qapp):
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


def _pump(n=20):
    from PySide6.QtCore import QCoreApplication
    for _ in range(n):
        QCoreApplication.processEvents()


def _boot():
    from design_editor import create_window
    engine, backend, window = create_window(show_setup=False)
    window.show()
    _pump()
    return engine, backend, window


def _pill_points():
    pts = [[0.45, 0.30], [0.70, 0.30], [0.70, 0.70], [0.45, 0.70]]
    for i in range(9):
        a = -math.pi / 2 + i * math.pi / 8
        pts.append([0.45 + 0.20 * math.cos(a + math.pi),
                    0.5 + 0.20 * math.sin(a + math.pi)])
    return pts


def _add_pill(window):
    QMetaObject.invokeMethod(window, 'addPath',
                             Q_ARG('QVariant', _pill_points()),
                             Q_ARG('QVariant', True),
                             Q_ARG('QVariant', None))
    _pump()
    window.setProperty('selection', [0])
    window.setProperty('selectedShape', 0)
    _pump()


def _walk(item):
    for child in item.childItems():
        yield child
        yield from _walk(child)


def _find_named(window, name):
    for obj in _walk(window.contentItem()):
        try:
            if obj.property('objectName') == name:
                return obj
        except Exception:
            continue
    return None


def _find_vsi(window):
    for obj in _walk(window.contentItem()):
        if 'VectorShapeItem' in obj.metaObject().className():
            return obj
    return None


def _shape_path(vsi):
    for obj in vsi.findChildren(object):
        if obj.metaObject().className() == 'QQuickShapePath':
            return obj
    return None


def _fill_name(shape_path):
    color = shape_path.property('fillColor')
    return color.name() if hasattr(color, 'name') else str(color)


def _blue_pixels(image, tol=14):
    """Count pixels close to #3355ff (the swatch applied by applySwatch)."""
    count = 0
    w, h = image.width(), image.height()
    for y in range(h):
        for x in range(w):
            c = image.pixelColor(x, y)
            if (abs(c.red() - 0x33) <= tol and
                    abs(c.green() - 0x55) <= tol and
                    abs(c.blue() - 0xff) <= tol):
                count += 1
    return count


def _scene(item, x, y):
    return item.mapToScene(QPointF(x, y))


def _apply_crop(window, sx=0.40, sy=0.35, sw=0.25, sh=0.30):
    window.setProperty('pendingCrop', {'sx': sx, 'sy': sy, 'sw': sw, 'sh': sh})
    QMetaObject.invokeMethod(window, 'applyCrop')
    _pump()


def test_r4_fill_and_stroke_stable_across_zoom_with_shape_tool(qml_warnings):
    """R4: paint render properties are zoom-invariant; blue paints at both
    zooms; repeated zooming never flips the values."""
    engine, backend, window = _boot()
    try:
        _add_pill(window)
        QMetaObject.invokeMethod(window, 'applySwatch',
                                 Q_ARG('QVariant', '#3355ff'),
                                 Q_ARG('QVariant', False))
        window.setProperty('tool', 'Shape')
        window.setProperty('selectedShape', 0)
        _pump()

        vsi = _find_vsi(window)
        assert vsi is not None, 'VectorShapeItem not instantiated for Path'
        shape_path = _shape_path(vsi)
        assert shape_path is not None, 'paint ShapePath missing'

        readings = []
        for zoom in (1, 6, 1):
            window.setProperty('zoom', zoom)
            QMetaObject.invokeMethod(window, 'zoomToSelection')
            _pump()
            style = vsi.property('styleData').toVariant()
            assert style.get('tint') == '#3355ff', (
                f'fill tint mutated at zoom={zoom}: {style.get("tint")!r}')
            readings.append((_fill_name(shape_path),
                             shape_path.property('strokeWidth'),
                             shape_path.property('strokeColor').name()))
            image = window.grabWindow()
            blue = _blue_pixels(image)
            assert blue > 500, (
                f'blue fill not painted at zoom={zoom} '
                f'(blue pixels={blue}) — black-flood regression')

        # zoom 1 -> 6 -> 1: identical render properties, no flip-flop
        assert readings[0] == readings[1] == readings[2], (
            f'render properties flipped across zooms: {readings}')
        assert readings[0][0] == '#3355ff'
        assert readings[0][1] and readings[0][1] > 0, 'stroke width lost'
        assert not qml_warnings.messages, qml_warnings.messages
    finally:
        window.close()
        backend.shutdown()


def test_r10_chrome_sits_on_paint_crop_rect_after_crop(qml_warnings):
    """R10(b): grips + selection outline == the paint clipper's crop rect
    (fails pre-fix, when chrome read the pre-crop full box)."""
    engine, backend, window = _boot()
    try:
        _add_pill(window)
        _apply_crop(window)
        window.setProperty('tool', 'Select')
        window.setProperty('selectedShape', 0)
        window.setProperty('selection', [0])
        _pump()

        vsi = _find_vsi(window)
        assert vsi is not None
        style = vsi.property('styleData').toVariant()
        # crop applied by applyCrop for box (0.40,0.35,0.25,0.30) on the
        # pill (0.25,0.30,0.45,0.40): clipL=1/3, clipT=0.125, ...
        assert style.get('clipL'), 'applyCrop did not set clipL'

        # The paint clipper's own crop rectangle, in scene coordinates.
        left = vsi.property('leftClip')
        top = vsi.property('topClip')
        right = vsi.property('rightClip')
        bottom = vsi.property('bottomClip')
        assert left > 0 and top > 0, 'VSI clipper shows no crop'
        paint_tl = _scene(vsi, left, top)
        paint_br = _scene(vsi, vsi.property('width') - right,
                          vsi.property('height') - bottom)

        grip_tl = _find_named(window, 'pick-grip-tl')
        grip_br = _find_named(window, 'pick-grip-br')
        selection = _find_named(window, 'object-selection')
        assert grip_tl is not None and grip_br is not None, 'grips missing'
        assert selection is not None, 'object-selection chrome missing'

        # grip centers (grips are 8/zoom wide, centered on the corner)
        g_tl = _scene(grip_tl, grip_tl.property('width') / 2,
                      grip_tl.property('height') / 2)
        g_br = _scene(grip_br, grip_br.property('width') / 2,
                      grip_br.property('height') / 2)
        s_tl = _scene(selection, 0, 0)
        s_br = _scene(selection, selection.property('width'),
                      selection.property('height'))

        for label, got in (('grip-tl', g_tl), ('selection-tl', s_tl)):
            assert abs(got.x() - paint_tl.x()) <= 2.0, (
                f'{label} x={got.x():.1f} off paint crop rect x='
                f'{paint_tl.x():.1f} (pre-crop chrome regression)')
            assert abs(got.y() - paint_tl.y()) <= 2.0, (
                f'{label} y={got.y():.1f} off paint crop rect y='
                f'{paint_tl.y():.1f}')
        for label, got in (('grip-br', g_br), ('selection-br', s_br)):
            assert abs(got.x() - paint_br.x()) <= 2.0
            assert abs(got.y() - paint_br.y()) <= 2.0

        # outline and handles agree with each other too (same source)
        assert abs(g_tl.x() - s_tl.x()) <= 1.5
        assert abs(g_tl.y() - s_tl.y()) <= 1.5
        assert not qml_warnings.messages, qml_warnings.messages
    finally:
        window.close()
        backend.shutdown()


def test_r10a_crop_frame_defaults_to_selection_bounds(qml_warnings):
    """R10(a): with the Crop tool active the frame is visible immediately
    (from the selection's post-crop bounds), before any drag creates
    activeBox/pendingCrop."""
    engine, backend, window = _boot()
    try:
        _add_pill(window)
        _apply_crop(window)
        window.setProperty('tool', 'Crop')
        window.setProperty('selectedShape', 0)
        window.setProperty('selection', [0])
        _pump()

        frame = _find_named(window, 'crop-frame')
        assert frame is not None, 'crop frame missing'
        assert frame.property('visible'), (
            'crop frame not visible with Crop tool + selection '
            '(pre-fix: box was null until a drag)')

        selection = _find_named(window, 'object-selection')
        assert selection is not None
        f_tl = _scene(frame, 0, 0)
        f_br = _scene(frame, frame.property('width'), frame.property('height'))
        s_tl = _scene(selection, 0, 0)
        s_br = _scene(selection, selection.property('width'),
                      selection.property('height'))
        assert abs(f_tl.x() - s_tl.x()) <= 1.5
        assert abs(f_tl.y() - s_tl.y()) <= 1.5
        assert abs(f_br.x() - s_br.x()) <= 1.5
        assert abs(f_br.y() - s_br.y()) <= 1.5
        assert not qml_warnings.messages, qml_warnings.messages
    finally:
        window.close()
        backend.shutdown()


def test_uncropped_chrome_stays_on_full_box(qml_warnings):
    """Guard: uncropped selection chrome is the full node box (today's
    behavior) — the single source must not move uncropped chrome."""
    engine, backend, window = _boot()
    try:
        _add_pill(window)
        window.setProperty('tool', 'Select')
        window.setProperty('selectedShape', 0)
        window.setProperty('selection', [0])
        _pump()

        vsi = _find_vsi(window)
        selection = _find_named(window, 'object-selection')
        assert vsi is not None and selection is not None
        # uncropped: outline == full box == VSI box (no crop insets)
        assert vsi.property('leftClip') == 0
        assert vsi.property('topClip') == 0
        s_tl = _scene(selection, 0, 0)
        v_tl = _scene(vsi, 0, 0)
        assert abs(s_tl.x() - v_tl.x()) <= 1.5
        assert abs(s_tl.y() - v_tl.y()) <= 1.5
        assert abs(selection.property('width') - vsi.property('width')) <= 1.5
        assert abs(selection.property('height') - vsi.property('height')) <= 1.5
        assert not qml_warnings.messages, qml_warnings.messages
    finally:
        window.close()
        backend.shutdown()
