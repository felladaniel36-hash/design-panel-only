"""Step 20 source guards: R7 notch wiring and R9 Pen snap + Shift conflicts."""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PANEL = (REPO / 'design_editor' / 'Panel.qml').read_text(encoding='utf-8')
VECTOR = (REPO / 'design_editor' / 'vector.js').read_text(encoding='utf-8')
TOOLS = (REPO / 'design_editor' / 'tools.js').read_text(encoding='utf-8')


def test_pen_placement_consumes_angle_snap():
    start = PANEL.index('else if(tool==="Pen")')
    block = PANEL[start:start + 900]
    assert 'AngleSnap.angleSnap(' in block
    assert 'Qt.ShiftModifier' in block
    assert 'penPoints.concat' in block


def test_pen_preview_consumes_angle_snap():
    assert PANEL.count('AngleSnap.angleSnap(') >= 2
    assert 'property var penHover' in PANEL
    assert 'hoverEnabled: panel.tool==="Pen"' in PANEL


def test_polygon_sides_control_is_a_recorded_menu():
    """Step 42 (spec T5): the SpinBox form was replaced by a side-count
    menu; the recorded-change behavior path below stays pinned as-is."""
    assert 'objectName:"polygonSidesMenu"' in PANEL
    assert 'panel.change(panel.selectedShape,"sides"' in PANEL


def test_notch_handle_grip_blocks_drag_through():
    start = PANEL.index('id: notchGrip')
    block = PANEL[start:start + 4500]
    assert 'preventStealing:true' in block
    assert 'shapes.setProperty(idx,"notches"' in block
    assert 'panel.record(before)' in block
    assert 'panel.restore(JSON.parse(before)' in block


def test_tools_copy_carries_notches_for_every_node():
    assert 'n.notches=o.notches===undefined' in TOOLS


def test_vector_js_exposes_notch_geometry_helpers():
    for signature in ('function readNotches', 'function polygonVertices',
                      'function polygonMidpoints', 'function polygonHandles'):
        assert signature in VECTOR
    # convert() Polygon branch consults the notch array
    start = VECTOR.index("o.kind==='Polygon'")
    block = VECTOR[start:start + 500]
    assert 'readNotches(o)' in block
    assert 'polygonVertices(count)' in block


def test_shift_shortcut_surface_is_only_nudges_and_known_combos():
    """Pen placement must not trip a Shift shortcut (R9 conflicts check).

    The only Shift-bound shortcuts in Panel.qml are the arrow nudges
    (Shift+Left/Right/Up/Down) and Alt+Shift+A / Ctrl+Shift+Z. A Pen
    Shift+click fires none of them; adding any new Shift+ shortcut fails
    this guard.
    """
    sequences = set(re.findall(r'Shift\+[A-Za-z0-9]+', PANEL))
    assert sequences == {'Shift+Left', 'Shift+Right', 'Shift+Up',
                         'Shift+Down', 'Shift+A', 'Shift+Z'}
